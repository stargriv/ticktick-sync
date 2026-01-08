from __future__ import annotations

import argparse
import base64
import http.server
import os
import socketserver
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Optional

import requests
from dotenv import load_dotenv


DEFAULT_AUTH_URL = "https://ticktick.com/oauth/authorize"
DEFAULT_TOKEN_URL = "https://ticktick.com/oauth/token"
DEFAULT_SCOPES = ["tasks:read", "tasks:write"]


class _CallbackHandler(http.server.BaseHTTPRequestHandler):
    auth_code: Optional[str] = None

    def do_GET(self):
        params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" in params:
            _CallbackHandler.auth_code = params["code"][0]
            self._respond(200, "Authentication Successful", "You can close this window.")
        else:
            self._respond(400, "Authentication Failed", "No code received.")

    def log_message(self, format, *args):  # noqa: N802
        return

    def _respond(self, status: int, title: str, message: str) -> None:
        self.send_response(status)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        html = f"<html><body><h2>{title}</h2><p>{message}</p></body></html>"
        self.wfile.write(html.encode())


def _build_auth_url(auth_url: str, client_id: str, redirect_uri: str, scopes: list[str], state: str) -> str:
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "state": state,
    }
    return f"{auth_url}?{urllib.parse.urlencode(params)}"


def _exchange_code(token_url: str, client_id: str, client_secret: str, code: str, redirect_uri: str, scopes: list[str]) -> dict:
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "scope": " ".join(scopes),
    }
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    headers = {
        "Authorization": f"Basic {basic}",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept-Encoding": None,
        "User-Agent": "ticktick-sync-auth",
    }
    resp = requests.post(token_url, data=data, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()


def _save_tokens(env_path: Path, client_id: str, client_secret: str, redirect_uri: str, port: int, tokens: dict) -> None:
    env = {}
    if env_path.exists():
        with env_path.open() as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k] = v
    env["TICKTICK_CLIENT_ID"] = client_id
    env["TICKTICK_CLIENT_SECRET"] = client_secret
    env["TICKTICK_REDIRECT_URI"] = redirect_uri
    env["TICKTICK_CALLBACK_PORT"] = str(port)
    env["TICKTICK_ACCESS_TOKEN"] = tokens.get("access_token", "")
    if "refresh_token" in tokens:
        env["TICKTICK_REFRESH_TOKEN"] = tokens.get("refresh_token", "")
    with env_path.open("w") as f:
        for k, v in env.items():
            f.write(f"{k}={v}\n")


def run_auth(client_id: Optional[str], client_secret: Optional[str], redirect_uri: str, port: int, env_file: Optional[str]) -> str:
    if env_file:
        load_dotenv(env_file)
    else:
        load_dotenv()

    auth_url = os.getenv("TICKTICK_AUTH_URL", DEFAULT_AUTH_URL)
    token_url = os.getenv("TICKTICK_TOKEN_URL", DEFAULT_TOKEN_URL)
    cid = client_id or os.getenv("TICKTICK_CLIENT_ID")
    csecret = client_secret or os.getenv("TICKTICK_CLIENT_SECRET")
    ruri = redirect_uri or os.getenv("TICKTICK_REDIRECT_URI") or "http://localhost:8000/callback"
    cport_env = os.getenv("TICKTICK_CALLBACK_PORT")
    try:
        cport_env_int = int(cport_env) if cport_env else None
    except ValueError:
        cport_env_int = None
    port_val = port or cport_env_int or 8000

    if not cid or not csecret:
        return "Missing client id/secret. Set TICKTICK_CLIENT_ID and TICKTICK_CLIENT_SECRET in .env or pass flags."

    state = base64.urlsafe_b64encode(os.urandom(24)).decode()
    url = _build_auth_url(auth_url, cid, ruri, DEFAULT_SCOPES, state)
    webbrowser.open(url)
    print("If the browser did not open, visit:")
    print(url)

    _CallbackHandler.auth_code = None
    with socketserver.TCPServer(("", port_val), _CallbackHandler) as httpd:
        httpd.timeout = 1.0
        deadline = time.time() + 300
        print(f"Waiting for callback on port {port_val} ...")
        while _CallbackHandler.auth_code is None and time.time() < deadline:
            httpd.handle_request()
        if _CallbackHandler.auth_code is None:
            return "Timed out waiting for authorization code."

    code = _CallbackHandler.auth_code
    try:
        tokens = _exchange_code(token_url, cid, csecret, code, ruri, DEFAULT_SCOPES)
    except Exception as e:  # pragma: no cover
        return f"Token exchange failed: {e}"

    env_path = Path(env_file) if env_file else Path(".env")
    _save_tokens(env_path, cid, csecret, ruri, port_val, tokens)
    return "Authentication successful. Tokens saved to .env."


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="TickTick OAuth helper")
    parser.add_argument("--client-id")
    parser.add_argument("--client-secret")
    parser.add_argument("--redirect-uri", help="Defaults to TICKTICK_REDIRECT_URI or http://localhost:8000/callback")
    parser.add_argument("--port", type=int, help="Defaults to TICKTICK_CALLBACK_PORT or 8000")
    parser.add_argument("--env-file", help="Path to .env file to read/write")
    args = parser.parse_args(argv)

    msg = run_auth(args.client_id, args.client_secret, args.redirect_uri, args.port, args.env_file)
    print(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())