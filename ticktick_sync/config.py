from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List, Optional

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None


@dataclass
class Config:
    jira_url: str
    jira_token: Optional[str]
    jira_user: Optional[str]
    jira_password: Optional[str]
    jira_verify_ssl: bool
    jira_ca_bundle: Optional[str]
    jira_jql: str

    ticktick_client_id: str
    ticktick_client_secret: str
    ticktick_redirect_uri: str
    ticktick_access_token: Optional[str]
    ticktick_refresh_token: Optional[str]
    ticktick_username: Optional[str]
    ticktick_password: Optional[str]

    ticktick_list_name: str
    ticktick_tags: List[str]

    state_file: str
    dry_run: bool = False


def _get_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.lower() in {"1", "true", "yes", "y"}


def load_config() -> Config:
    if load_dotenv:
        load_dotenv()

    jira_url = os.getenv("JIRA_URL", "").strip()
    if not jira_url:
        raise ValueError("JIRA_URL must be set")

    jira_token = os.getenv("JIRA_TOKEN")
    jira_user = os.getenv("JIRA_USER")
    jira_password = os.getenv("JIRA_PASSWORD")
    jira_verify_ssl = _get_bool("JIRA_VERIFY_SSL", True)
    jira_ca_bundle = os.getenv("JIRA_CA_BUNDLE") or None

    default_jql = "assignee = currentUser() AND statusCategory != Done"
    jira_jql = os.getenv("JIRA_JQL", default_jql)

    tick_client_id = os.getenv("TICKTICK_CLIENT_ID", "").strip()
    tick_client_secret = os.getenv("TICKTICK_CLIENT_SECRET", "").strip()
    tick_redirect_uri = os.getenv("TICKTICK_REDIRECT_URI", "http://localhost:8080/callback").strip()
    tick_access_token = os.getenv("TICKTICK_ACCESS_TOKEN") or None
    tick_refresh_token = os.getenv("TICKTICK_REFRESH_TOKEN") or None
    tick_user_raw = os.getenv("TICKTICK_USERNAME", "").strip()
    tick_pass_raw = os.getenv("TICKTICK_PASSWORD", "").strip()
    tick_user = tick_user_raw if tick_user_raw else None
    tick_pass = tick_pass_raw if tick_pass_raw else None
    if not tick_client_id or not tick_client_secret:
        raise ValueError("TICKTICK_CLIENT_ID and TICKTICK_CLIENT_SECRET must be set")
    if not (tick_access_token or (tick_user and tick_pass)):
        raise ValueError("Provide either TICKTICK_ACCESS_TOKEN or TICKTICK_USERNAME and TICKTICK_PASSWORD")

    list_name = os.getenv("TICKTICK_LIST_NAME", "Jira").strip()
    tags_raw = os.getenv("TICKTICK_TAGS", "jira-sync")
    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]

    state_file = os.getenv("STATE_FILE", ".data/state.json").strip()

    return Config(
        jira_url=jira_url,
        jira_token=jira_token,
        jira_user=jira_user,
        jira_password=jira_password,
        jira_verify_ssl=jira_verify_ssl,
        jira_ca_bundle=jira_ca_bundle,
        jira_jql=jira_jql,
        ticktick_client_id=tick_client_id,
        ticktick_client_secret=tick_client_secret,
        ticktick_redirect_uri=tick_redirect_uri,
        ticktick_access_token=tick_access_token,
        ticktick_refresh_token=tick_refresh_token,
        ticktick_username=tick_user,
        ticktick_password=tick_pass,
        ticktick_list_name=list_name,
        ticktick_tags=tags,
        state_file=state_file,
    )
