from __future__ import annotations

import json
import os
from typing import Dict, List

from .jira_client import JiraClient
from .ticktick_client import TickTickClient
from .config import Config
from requests import HTTPError


class State:
    def __init__(self, path: str):
        self.path = path
        self.map: Dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    self.map = json.load(f)
            except Exception:
                self.map = {}
        else:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)

    def save(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.map, f, indent=2, sort_keys=True)


def build_jira_client(cfg: Config) -> JiraClient:
    return JiraClient(
        server_url=cfg.jira_url,
        verify_ssl=cfg.jira_verify_ssl,
        ca_bundle=cfg.jira_ca_bundle,
        token=cfg.jira_token,
        user=cfg.jira_user,
        password=cfg.jira_password,
    )


def build_ticktick_client(cfg: Config) -> TickTickClient:
    return TickTickClient(
        client_id=cfg.ticktick_client_id,
        client_secret=cfg.ticktick_client_secret,
        redirect_uri=cfg.ticktick_redirect_uri,
        username=cfg.ticktick_username,
        password=cfg.ticktick_password,
        access_token=cfg.ticktick_access_token,
        refresh_token=cfg.ticktick_refresh_token,
    )


def clean(cfg: Config) -> Dict[str, int]:
    import re

    state = State(cfg.state_file)
    tick = build_ticktick_client(cfg)

    target_list = tick.get_or_create_list(cfg.ticktick_list_name)
    project_id = target_list.get("id") or target_list.get("projectId")
    if not project_id:
        raise RuntimeError("Could not resolve TickTick list id")

    try:
        all_tasks = tick.list_tasks(project_id)
    except HTTPError as e:
        print(f"Failed to list tasks for clean: {e}")
        return {"deleted": 0, "total_tasks": 0}

    # Filter to only Jira-synced tasks:
    # 1. Tasks in the state mapping (known Jira tasks)
    # 2. Tasks with title matching Jira pattern (KEY-NUMBER - description)
    # 3. Skip tasks with incomplete subtasks
    jira_pattern = re.compile(r'^[A-Z]+-\d+\s*-')
    state_task_ids = set(state.map.values())

    tasks = []
    skipped_tasks = []
    tasks_with_incomplete_subtasks = []

    for t in all_tasks:
        task_id = t.get("id") or t.get("taskId")
        title = t.get("title") or ""

        # Check if this is a Jira task
        is_jira_task = task_id in state_task_ids or jira_pattern.match(title)

        if is_jira_task:
            # Check for incomplete subtasks
            items = t.get("items", [])
            has_incomplete_subtasks = False

            if items:
                # Check if any subtask is not completed (status != 2)
                incomplete_count = sum(1 for item in items if item.get("status", 0) != 2)
                has_incomplete_subtasks = incomplete_count > 0

            if has_incomplete_subtasks:
                tasks_with_incomplete_subtasks.append(t)
            else:
                tasks.append(t)
        else:
            skipped_tasks.append(t)

    deleted = 0
    list_name = target_list.get("name") or cfg.ticktick_list_name

    if skipped_tasks:
        print(f"Skipping {len(skipped_tasks)} non-Jira tasks:")
        for t in skipped_tasks:
            title = t.get("title") or "(no title)"
            print(f" - {title}")
        print()

    if tasks_with_incomplete_subtasks:
        print(f"Skipping {len(tasks_with_incomplete_subtasks)} Jira tasks with incomplete subtasks:")
        for t in tasks_with_incomplete_subtasks:
            title = t.get("title") or "(no title)"
            items = t.get("items", [])
            incomplete_count = sum(1 for item in items if item.get("status", 0) != 2)
            total_count = len(items)
            print(f" - {title} ({incomplete_count}/{total_count} subtasks incomplete)")
        print()

    if cfg.dry_run:
        print(f"Dry-run: would delete {len(tasks)} Jira-synced tasks from list '{list_name}'")
        for t in tasks:
            task_id = t.get("id") or t.get("taskId") or "?"
            title = t.get("title") or "(no title)"
            items = t.get("items", [])
            if items:
                print(f" - {title} [{task_id}] (all {len(items)} subtasks completed)")
            else:
                print(f" - {title} [{task_id}]")
        return {"deleted": 0, "total_tasks": len(tasks), "skipped": len(skipped_tasks), "protected": len(tasks_with_incomplete_subtasks)}

    if tasks:
        print(f"About to delete {len(tasks)} Jira-synced tasks from list '{list_name}':")
        for t in tasks:
            task_id = t.get("id") or t.get("taskId") or "?"
            title = t.get("title") or "(no title)"
            items = t.get("items", [])
            if items:
                print(f" - {title} [{task_id}] (all {len(items)} subtasks completed)")
            else:
                print(f" - {title} [{task_id}]")
        confirm = input("Type YES to confirm deletion: ").strip()
        if confirm != "YES":
            print("Clean aborted; no tasks deleted.")
            return {"deleted": 0, "total_tasks": len(tasks), "skipped": len(skipped_tasks), "protected": len(tasks_with_incomplete_subtasks)}

    for t in tasks:
        task_id = t.get("id") or t.get("taskId")
        if not task_id:
            continue
        tick.delete_task(project_id, task_id)
        deleted += 1

    if not cfg.dry_run:
        # Only clear state for deleted tasks, keep mappings for protected tasks
        if tasks_with_incomplete_subtasks:
            # Preserve state for tasks with incomplete subtasks
            preserved_keys = set()
            for t in tasks_with_incomplete_subtasks:
                # Find the Jira key from the title
                title = t.get("title", "")
                if " - " in title:
                    key = title.split(" - ")[0]
                    if key in state.map:
                        preserved_keys.add(key)

            # Clear state only for deleted tasks
            new_state = {k: v for k, v in state.map.items() if k in preserved_keys}
            state.map = new_state
        else:
            state.map = {}
        state.save()

    return {"deleted": deleted, "total_tasks": len(tasks), "skipped": len(skipped_tasks), "protected": len(tasks_with_incomplete_subtasks)}


def sync(cfg: Config) -> Dict[str, int]:
    state = State(cfg.state_file)
    jira = build_jira_client(cfg)
    tick = build_ticktick_client(cfg)

    target_list = tick.get_or_create_list(cfg.ticktick_list_name)
    project_id = target_list.get("id") or target_list.get("projectId")
    if not project_id:
        raise RuntimeError("Could not resolve TickTick list id")

    issues = jira.get_assigned_issues(cfg.jira_jql)

    created = 0
    updated = 0
    errors = 0

    for issue in issues:
        key = issue["key"]
        title = f"{key} - {issue['summary']}".strip()
        desc = f"Jira: {issue['url']}\nStatus: {issue.get('status') or ''}\nPriority: {issue.get('priority') or ''}".strip()
        tags = list(cfg.ticktick_tags)
        if key not in state.map:
            # Try to find an existing task in the project before creating
            existing_task = None
            try:
                tasks = tick.list_tasks(project_id)
                for t in tasks:
                    t_title = t.get("title") or ""
                    if t_title.startswith(f"{key} -"):
                        existing_task = t
                        break
            except Exception:
                existing_task = None

            if existing_task:
                task_id = existing_task.get("id") or existing_task.get("taskId")
                if task_id:
                    state.map[key] = task_id
                    if cfg.dry_run:
                        updated += 1
                        continue
                    try:
                        tick.update_task(task_id=task_id, project_id=project_id, title=title, description=desc, tags=tags, due=issue.get("due"))
                        updated += 1
                        continue
                    except HTTPError:
                        pass  # fall through to create

            if cfg.dry_run:
                created += 1
                continue
            task = tick.create_task(project_id=project_id, title=title, description=desc, tags=tags, due=issue.get("due"))
            task_id = task.get("id")
            if task_id:
                state.map[key] = task_id
                created += 1
        else:
            if cfg.dry_run:
                updated += 1
                continue
            task_id = state.map[key]
            existing = None
            try:
                existing = tick.get_task(project_id, task_id)
            except HTTPError:
                existing = None

            if existing is None:
                # Task missing or inaccessible; try to find by title in the project before recreating
                found = None
                try:
                    tasks = tick.list_tasks(project_id)
                    for t in tasks:
                        t_title = t.get("title") or ""
                        if t_title.startswith(f"{key} -"):
                            found = t
                            break
                except Exception:
                    found = None

                if found:
                    remap_id = found.get("id") or found.get("taskId")
                    if remap_id:
                        state.map[key] = remap_id
                        task_id = remap_id
                    else:
                        found = None

                if found is None:
                    if cfg.dry_run:
                        updated += 1
                        continue
                    new_task = tick.create_task(project_id=project_id, title=title, description=desc, tags=tags, due=issue.get("due"))
                    new_id = new_task.get("id")
                    if new_id:
                        state.map[key] = new_id
                        updated += 1
                    continue
            try:
                tick.update_task(task_id=task_id, project_id=project_id, title=title, description=desc, tags=tags, due=issue.get("due"))
                updated += 1
            except HTTPError as e:
                status = getattr(e.response, "status_code", None)
                if status in (404, 410):
                    # Only recreate if the original task is gone
                    if cfg.dry_run:
                        updated += 1
                        continue
                    new_task = tick.create_task(project_id=project_id, title=title, description=desc, tags=tags, due=issue.get("due"))
                    new_id = new_task.get("id")
                    if new_id:
                        state.map[key] = new_id
                        updated += 1
                    else:
                        raise e
                elif status == 500:
                    # Some missing tasks return 500; check existence then recreate if gone
                    exists = None
                    try:
                        exists = tick.get_task(project_id, task_id)
                    except HTTPError:
                        exists = None
                    if exists is None:
                        if cfg.dry_run:
                            updated += 1
                            continue
                        new_task = tick.create_task(project_id=project_id, title=title, description=desc, tags=tags, due=issue.get("due"))
                        new_id = new_task.get("id")
                        if new_id:
                            state.map[key] = new_id
                            updated += 1
                        else:
                            raise e
                    else:
                        errors += 1
                        msg = getattr(e.response, "text", "") or str(e)
                        print(f"Warn: update failed for {key} (status {status}): {msg}")
                        continue
                else:
                    # Surface non-missing failures but keep moving to avoid duplicates
                    errors += 1
                    msg = getattr(e.response, "text", "") or str(e)
                    print(f"Warn: update failed for {key} (status {status}): {msg}")
                    continue

    if not cfg.dry_run:
        state.save()

    return {"created": created, "updated": updated, "errors": errors, "total_issues": len(issues)}
