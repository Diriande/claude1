import datetime as dt

import pytest

from jira_report.errors import JiraFieldNotFoundError, JiraResponseFormatError
from jira_report.links import discover_block_link_type
from jira_report.parsing import parse_issue, parse_sprint


def test_parse_sprint(load_fixture):
    sprint_json = load_fixture("sprint.json")
    sprint = parse_sprint(sprint_json)
    assert sprint.id == 37
    assert sprint.name == "Sprint 2"
    assert sprint.state == "active"
    assert sprint.start == dt.date(2026, 7, 21)
    assert sprint.end == dt.date(2026, 8, 1)


def test_parse_sprint_without_dates_is_valid(load_fixture):
    board_sprints = load_fixture("board_sprints.json")
    future_sprint = next(s for s in board_sprints["values"] if s["name"] == "Sprint 3")
    sprint = parse_sprint(future_sprint)
    assert sprint.start is None
    assert sprint.end is None


def test_parse_sprint_missing_required_keys_raises():
    with pytest.raises(JiraResponseFormatError):
        parse_sprint({"state": "active"})


@pytest.fixture
def block_link_type(load_fixture):
    return discover_block_link_type(load_fixture("issue_link_types.json"))


def test_parse_issue_full_pipeline(load_fixture, block_link_type):
    sprint = parse_sprint(load_fixture("sprint.json"))
    sprint_issues = load_fixture("sprint_issues.json")
    proj2 = sprint_issues["issues"][1]

    issue = parse_issue(proj2, "customfield_10016", "Estimation", block_link_type, sprint)

    assert issue.key == "PROJ-2"
    assert issue.summary == "API backend"
    assert issue.points == 8.0
    assert issue.status == "In Progress"
    assert issue.progress == 0.5
    assert issue.sprint_name == "Sprint 2"
    assert issue.sprint_start == dt.date(2026, 7, 21)
    assert issue.depends_on == ["PROJ-1"]


def test_parse_issue_ignores_fragile_raw_sprint_field(load_fixture, block_link_type):
    """issue_full.json carries the legacy greenhopper Sprint string in
    customfield_10020 - parse_issue must never touch it; sprint info always
    comes from the `sprint` argument (resolved via the Agile API)."""
    sprint = parse_sprint(load_fixture("sprint.json"))
    issue_json = load_fixture("issue_full.json")

    issue = parse_issue(issue_json, "customfield_10016", "Estimation", block_link_type, sprint)

    assert issue.key == "PROJ-3"
    assert issue.points == 5.0
    assert issue.sprint_name == "Sprint 2"
    assert issue.depends_on == ["PROJ-1"]


def test_parse_issue_missing_points_field_defaults_to_zero(load_fixture, block_link_type):
    sprint = parse_sprint(load_fixture("sprint.json"))
    issue_json = {
        "key": "PROJ-42",
        "fields": {
            "summary": "No estimate set",
            "status": {"name": "To Do"},
        },
    }
    issue = parse_issue(issue_json, "customfield_10016", "Estimation", block_link_type, sprint)
    assert issue.points == 0.0


def test_parse_issue_missing_summary_raises_explicit_error(load_fixture, block_link_type):
    sprint = parse_sprint(load_fixture("sprint.json"))
    issue_json = {"key": "PROJ-42", "fields": {"status": {"name": "To Do"}}}
    with pytest.raises(JiraResponseFormatError) as exc_info:
        parse_issue(issue_json, "customfield_10016", "Estimation", block_link_type, sprint)
    assert "fields.summary" in str(exc_info.value)
    assert "PROJ-42" in str(exc_info.value)


def test_parse_issue_unknown_status_raises_explicit_error(load_fixture, block_link_type):
    sprint = parse_sprint(load_fixture("sprint.json"))
    issue_json = {
        "key": "PROJ-42",
        "fields": {"summary": "Weird status", "status": {"name": "Weird Custom Status"}},
    }
    with pytest.raises(JiraFieldNotFoundError) as exc_info:
        parse_issue(issue_json, "customfield_10016", "Estimation", block_link_type, sprint)
    assert "Weird Custom Status" in str(exc_info.value)


def test_parse_issue_non_numeric_points_raises_explicit_error(block_link_type):
    sprint = None
    issue_json = {
        "key": "PROJ-42",
        "fields": {
            "summary": "Bad points type",
            "status": {"name": "To Do"},
            "customfield_10016": "not-a-number",
        },
    }
    with pytest.raises(JiraResponseFormatError) as exc_info:
        parse_issue(issue_json, "customfield_10016", "Estimation", block_link_type, sprint)
    assert "customfield_10016" in str(exc_info.value)
