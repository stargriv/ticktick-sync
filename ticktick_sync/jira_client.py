from __future__ import annotations

from typing import Dict, List, Optional

from jira import JIRA


class JiraClient:
    def __init__(self, server_url: str, verify_ssl: bool, ca_bundle: Optional[str], token: Optional[str], user: Optional[str], password: Optional[str]):
        # Use CA bundle if provided, otherwise use verify_ssl boolean
        verify = ca_bundle if ca_bundle else verify_ssl
        options = {"server": server_url, "verify": verify}
        if token:
            self.jira = JIRA(options=options, token_auth=token)
        elif user and password:
            self.jira = JIRA(options=options, basic_auth=(user, password))
        else:
            raise ValueError("Jira authentication not configured: set JIRA_TOKEN or JIRA_USER/JIRA_PASSWORD")

    def get_assigned_issues(self, jql: str, max_results: int = 1000) -> List[Dict]:
        issues = self.jira.search_issues(jql, maxResults=max_results)
        results: List[Dict] = []
        for i in issues:
            fields = i.fields
            results.append(
                {
                    "key": i.key,
                    "summary": getattr(fields, "summary", ""),
                    "status": getattr(getattr(fields, "status", None), "name", None),
                    "priority": getattr(getattr(fields, "priority", None), "name", None),
                    "due": getattr(fields, "duedate", None),
                    "url": f"{self.jira._options['server']}/browse/{i.key}",
                }
            )
        return results
