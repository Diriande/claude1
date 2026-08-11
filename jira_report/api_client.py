"""Thin HTTP layer for the Jira Cloud REST API v3 and Agile API 1.0.

Design goal: every function here does exactly one HTTP call (or a paginated
series of the *same* call) and returns the already-deserialized JSON body,
untouched. No field lookups, no business logic. This makes the *parsing*
layer (jira_report/parsing.py, fields.py, links.py) testable against static
JSON fixtures without any of this module being involved, and makes this
module trivial to eyeball against the official API docs.

Endpoints used (Jira Cloud REST API v3 / Agile API 1.0, as documented at
https://developer.atlassian.com/cloud/jira/platform/rest/v3/
and https://developer.atlassian.com/cloud/jira/software/rest/):

- GET /rest/api/3/myself
- GET /rest/api/3/field
- GET /rest/api/3/issueLinkType
- GET /rest/agile/1.0/board/{boardId}/sprint
- GET /rest/agile/1.0/sprint/{sprintId}
- GET /rest/agile/1.0/sprint/{sprintId}/issue
"""
from __future__ import annotations

from typing import Any

import requests

from jira_report.errors import JiraAPIError, JiraAuthError

DEFAULT_TIMEOUT = 30


def _get(session: requests.Session, url: str, params: dict[str, Any] | None = None) -> dict:
    response = session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
    if response.status_code in (401, 403):
        raise JiraAuthError(response.status_code, response.url, response.text)
    if not response.ok:
        raise JiraAPIError(response.status_code, response.url, response.text)
    return response.json()


def make_session(email: str, api_token: str) -> requests.Session:
    session = requests.Session()
    session.auth = (email, api_token)
    session.headers.update({"Accept": "application/json"})
    return session


def get_myself(session: requests.Session, base_url: str) -> dict:
    """GET /rest/api/3/myself - used for --check-auth. Returns the raw user JSON
    (documented fields include at least "accountId", "displayName", "emailAddress")."""
    return _get(session, f"{base_url}/rest/api/3/myself")


def get_field_list(session: requests.Session, base_url: str) -> list[dict]:
    """GET /rest/api/3/field - returns a flat JSON array of field descriptors,
    each with at least "id", "key", "name", "custom" (bool)."""
    result = _get(session, f"{base_url}/rest/api/3/field")
    return result


def get_issue_link_types(session: requests.Session, base_url: str) -> dict:
    """GET /rest/api/3/issueLinkType - returns {"issueLinkTypes": [{"id", "name",
    "inward", "outward"}, ...]}."""
    return _get(session, f"{base_url}/rest/api/3/issueLinkType")


def get_board_sprints(session: requests.Session, base_url: str, board_id: int,
                      state: str | None = None) -> list[dict]:
    """GET /rest/agile/1.0/board/{boardId}/sprint (paginated via startAt/maxResults,
    terminated by "isLast": true). Returns the concatenated "values" list, each
    entry a sprint descriptor with "id", "name", "state", "startDate", "endDate",
    "boardId".

    `state` may be a comma-separated list among "active", "future", "closed",
    matching the API's own `state` query parameter.
    """
    sprints: list[dict] = []
    start_at = 0
    while True:
        params: dict[str, Any] = {"startAt": start_at, "maxResults": 50}
        if state:
            params["state"] = state
        page = _get(session, f"{base_url}/rest/agile/1.0/board/{board_id}/sprint", params=params)
        sprints.extend(page.get("values", []))
        if page.get("isLast", True):
            break
        start_at += page.get("maxResults", 50)
    return sprints


def get_sprint(session: requests.Session, base_url: str, sprint_id: int) -> dict:
    """GET /rest/agile/1.0/sprint/{sprintId} - returns a single sprint descriptor
    ("id", "name", "state", "startDate", "endDate", "boardId")."""
    return _get(session, f"{base_url}/rest/agile/1.0/sprint/{sprint_id}")


def get_sprint_issues(session: requests.Session, base_url: str, sprint_id: int,
                       jql: str | None = None, fields: list[str] | None = None) -> list[dict]:
    """GET /rest/agile/1.0/sprint/{sprintId}/issue (paginated via startAt/maxResults
    /total). Supports narrowing with an additional `jql` filter and restricting
    the returned `fields`, both passed straight through as query parameters
    (documented, supported by this endpoint). Returns the concatenated "issues"
    list, each a full issue resource ("key", "fields": {...})."""
    issues: list[dict] = []
    start_at = 0
    while True:
        params: dict[str, Any] = {"startAt": start_at, "maxResults": 50}
        if jql:
            params["jql"] = jql
        if fields:
            params["fields"] = ",".join(fields)
        page = _get(session, f"{base_url}/rest/agile/1.0/sprint/{sprint_id}/issue", params=params)
        page_issues = page.get("issues", [])
        issues.extend(page_issues)
        total = page.get("total")
        start_at += len(page_issues)
        if not page_issues or (total is not None and start_at >= total):
            break
    return issues
