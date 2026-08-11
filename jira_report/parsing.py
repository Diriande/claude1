"""Pure parsing functions: deserialized Jira JSON in, domain objects out.

Nothing in this module performs network I/O - every function takes JSON
that has already been decoded (e.g. `response.json()` or a fixture loaded
with `json.load`), which is what makes it unit-testable with static
fixtures per the project's constraints (no live Jira instance reachable
during development).
"""
from __future__ import annotations

from datetime import date, datetime

from jira_report.errors import JiraFieldNotFoundError, JiraResponseFormatError
from jira_report.links import extract_depends_on
from jira_report.models import DEFAULT_STATUS_PROGRESS, Issue, Sprint


def _parse_jira_datetime(value: str) -> date:
    # Jira Cloud dates are ISO-8601, e.g. "2021-05-06T15:22:00.000Z".
    normalized = value.replace("Z", "+00:00")
    return datetime.fromisoformat(normalized).date()


def parse_sprint(sprint_json: dict) -> Sprint:
    """Parse a single sprint resource, as returned by
    GET /rest/agile/1.0/board/{boardId}/sprint (one entry of "values") or
    GET /rest/agile/1.0/sprint/{sprintId}.

    Documented shape: {"id", "name", "state", "startDate", "endDate",
    "completeDate", "boardId", "goal"}. `startDate`/`endDate` are absent on
    sprints that have not started yet (valid, not an error).
    """
    if "id" not in sprint_json or "name" not in sprint_json:
        raise JiraResponseFormatError(
            context="parsing a sprint resource",
            expected_path="'id' and 'name' keys on the sprint object",
            raw_snippet=str(sprint_json),
        )

    start = sprint_json.get("startDate")
    end = sprint_json.get("endDate")
    return Sprint(
        id=sprint_json["id"],
        name=sprint_json["name"],
        state=sprint_json.get("state"),
        start=_parse_jira_datetime(start) if start else None,
        end=_parse_jira_datetime(end) if end else None,
    )


def _resolve_progress(status_name: str, status_progress_map: dict[str, float]) -> float:
    normalized_map = {k.strip().lower(): v for k, v in status_progress_map.items()}
    key = status_name.strip().lower()
    if key not in normalized_map:
        raise JiraFieldNotFoundError(
            what="a progress mapping for this issue's status",
            searched_for=status_name,
            available=list(status_progress_map.keys()),
            hint="Add this status to the --status-map (or the default map in "
                 "jira_report/models.py:DEFAULT_STATUS_PROGRESS) so this tool "
                 "knows what completion fraction it represents.",
        )
    return normalized_map[key]


def parse_issue(issue_json: dict, points_field_id: str, points_field_name: str,
                 block_link_type: dict, sprint: Sprint | None,
                 status_progress_map: dict[str, float] | None = None) -> Issue:
    """Parse a single issue resource (as returned inside the "issues" array of
    GET /rest/agile/1.0/sprint/{sprintId}/issue) into an `Issue`.

    `points_field_id` is the customfield id resolved via
    jira_report.fields.discover_points_field - passed in explicitly rather
    than re-discovered per issue.
    """
    status_progress_map = status_progress_map or DEFAULT_STATUS_PROGRESS

    key = issue_json.get("key")
    if not key:
        raise JiraResponseFormatError(
            context="parsing an issue",
            expected_path="'key' at the top level of the issue resource",
            raw_snippet=str(issue_json)[:300],
        )

    fields = issue_json.get("fields")
    if fields is None:
        raise JiraResponseFormatError(
            context="parsing an issue",
            expected_path="'fields' object",
            issue_key=key,
        )

    summary = fields.get("summary")
    if summary is None:
        raise JiraResponseFormatError(
            context="parsing an issue",
            expected_path="fields.summary",
            issue_key=key,
        )

    status = fields.get("status")
    if not status or not status.get("name"):
        raise JiraResponseFormatError(
            context="parsing an issue",
            expected_path="fields.status.name",
            issue_key=key,
            raw_snippet=str(status),
        )
    status_name = status["name"]

    points_raw = fields.get(points_field_id)
    if points_raw is None:
        points = 0.0
    elif isinstance(points_raw, (int, float)):
        points = float(points_raw)
    else:
        raise JiraResponseFormatError(
            context=f"parsing the points field '{points_field_name}' ({points_field_id})",
            expected_path=f"fields.{points_field_id} to be a number",
            issue_key=key,
            raw_snippet=repr(points_raw),
        )

    progress = _resolve_progress(status_name, status_progress_map)
    depends_on = extract_depends_on(issue_json, block_link_type)

    return Issue(
        key=key,
        summary=summary,
        points=points,
        status=status_name,
        progress=progress,
        sprint_name=sprint.name if sprint else None,
        sprint_start=sprint.start if sprint else None,
        sprint_end=sprint.end if sprint else None,
        depends_on=depends_on,
    )
