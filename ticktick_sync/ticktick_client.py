from __future__ import annotations

from datetime import datetime, date
from typing import Dict, List, Optional

import requests

BASE = "https://api.ticktick.com/open/v1"


def _parse_due(due: Optional[str]) -> Optional[str]:
    if not due:
        return None
    try:
        # Accept full ISO datetime
        datetime.fromisoformat(due)
        return due
    except Exception:
        try:
            d = date.fromisoformat(due)
            return d.isoformat()
        except Exception:
            return None


class TickTickClient:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        username: Optional[str],
        password: Optional[str],
        access_token: Optional[str],
        refresh_token: Optional[str],
    ):
        if not access_token:
            raise ValueError("TICKTICK_ACCESS_TOKEN required for open API")
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        })

    def get_or_create_list(self, name: str) -> Dict:
        resp = self.session.get(f"{BASE}/project")
        resp.raise_for_status()
        projects = resp.json()
        for p in projects:
            if p.get("name") == name:
                return {"id": p.get("id"), "name": p.get("name")}
        create = self.session.post(f"{BASE}/project", json={"name": name})
        create.raise_for_status()
        proj = create.json()
        return {"id": proj.get("id"), "name": proj.get("name")}

    def list_tasks(self, project_id: str) -> List[Dict]:
        # Use /project/{projectId}/data endpoint instead of /task?projectId=...
        # This endpoint returns project data including all tasks
        resp = self.session.get(f"{BASE}/project/{project_id}/data")
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        data = resp.json()
        return data.get("tasks", [])

    def delete_task(self, project_id: str, task_id: str) -> None:
        # V1 API requires project_id in the URL: /project/{projectId}/task/{taskId}
        resp = self.session.delete(f"{BASE}/project/{project_id}/task/{task_id}")
        if resp.status_code == 404:
            return
        resp.raise_for_status()

    def create_task(self, project_id: str, title: str, description: Optional[str], tags: List[str], due: Optional[str]) -> Dict:
        payload: Dict = {
            "title": title,
            "projectId": project_id,
            "content": description or "",
            "tags": tags or [],
        }
        parsed_due = _parse_due(due)
        if parsed_due:
            payload["dueDate"] = parsed_due
        resp = self.session.post(f"{BASE}/task", json=payload)
        resp.raise_for_status()
        return {"id": resp.json().get("id")}

    def get_task(self, project_id: str, task_id: str) -> Optional[Dict]:
        # V1 API requires project_id in the URL: /project/{projectId}/task/{taskId}
        resp = self.session.get(f"{BASE}/project/{project_id}/task/{task_id}")
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()

    def update_task(self, task_id: str, project_id: str, title: Optional[str] = None, description: Optional[str] = None, tags: Optional[List[str]] = None, due: Optional[str] = None) -> Dict:
        # V1 API uses POST (not PUT) for updates
        payload: Dict = {"id": task_id, "projectId": project_id}
        if title is not None:
            payload["title"] = title
        if description is not None:
            payload["content"] = description
        if tags is not None:
            payload["tags"] = tags
        parsed_due = _parse_due(due)
        if parsed_due is not None:
            payload["dueDate"] = parsed_due
        resp = self.session.post(f"{BASE}/task/{task_id}", json=payload)
        resp.raise_for_status()
        return {"id": resp.json().get("id")}
