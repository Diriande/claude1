"""Tests for the pagination and error-mapping logic in api_client.py, using a
fake requests.Session so no real network call is ever made - only the
already-decided-upon JSON shapes documented for these endpoints are used."""
import pytest

from jira_report.api_client import get_board_sprints, get_sprint_issues
from jira_report.errors import JiraAPIError, JiraAuthError


class FakeResponse:
    def __init__(self, status_code, json_body, url):
        self.status_code = status_code
        self._json_body = json_body
        self.url = url
        self.text = str(json_body)

    @property
    def ok(self):
        return 200 <= self.status_code < 300

    def json(self):
        return self._json_body


class FakeSession:
    def __init__(self, responses):
        # responses: list of dicts to return in order, one per .get() call
        self._responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        status_code, body = self._responses.pop(0)
        return FakeResponse(status_code, body, url)


def test_get_board_sprints_paginates_until_is_last_true():
    page1 = (200, {"maxResults": 2, "startAt": 0, "isLast": False,
                   "values": [{"id": 1, "name": "Sprint 1"}, {"id": 2, "name": "Sprint 2"}]})
    page2 = (200, {"maxResults": 2, "startAt": 2, "isLast": True,
                   "values": [{"id": 3, "name": "Sprint 3"}]})
    session = FakeSession([page1, page2])

    sprints = get_board_sprints(session, "https://example.atlassian.net", board_id=5)

    assert [s["id"] for s in sprints] == [1, 2, 3]
    assert len(session.calls) == 2
    assert session.calls[0][1]["startAt"] == 0
    assert session.calls[1][1]["startAt"] == 2


def test_get_sprint_issues_paginates_until_total_reached():
    page1 = (200, {"startAt": 0, "maxResults": 1, "total": 2,
                   "issues": [{"key": "PROJ-1"}]})
    page2 = (200, {"startAt": 1, "maxResults": 1, "total": 2,
                   "issues": [{"key": "PROJ-2"}]})
    session = FakeSession([page1, page2])

    issues = get_sprint_issues(session, "https://example.atlassian.net", sprint_id=37)

    assert [i["key"] for i in issues] == ["PROJ-1", "PROJ-2"]


def test_get_sprint_issues_passes_jql_and_fields_through():
    page = (200, {"startAt": 0, "maxResults": 50, "total": 0, "issues": []})
    session = FakeSession([page])

    get_sprint_issues(session, "https://example.atlassian.net", sprint_id=37,
                       jql="priority = High", fields=["summary", "customfield_10016"])

    _, params = session.calls[0]
    assert params["jql"] == "priority = High"
    assert params["fields"] == "summary,customfield_10016"


def test_401_raises_jira_auth_error_with_actionable_message():
    session = FakeSession([(401, {"errorMessages": ["Unauthorized"]})])
    with pytest.raises(JiraAuthError) as exc_info:
        get_board_sprints(session, "https://example.atlassian.net", board_id=5)
    message = str(exc_info.value)
    assert "JIRA_EMAIL" in message
    assert "JIRA_API_TOKEN" in message


def test_403_raises_jira_auth_error():
    session = FakeSession([(403, {"errorMessages": ["Forbidden"]})])
    with pytest.raises(JiraAuthError):
        get_board_sprints(session, "https://example.atlassian.net", board_id=5)


def test_other_error_status_raises_jira_api_error():
    session = FakeSession([(500, {"errorMessages": ["Internal error"]})])
    with pytest.raises(JiraAPIError):
        get_board_sprints(session, "https://example.atlassian.net", board_id=5)
