"""Exceptions raised by this tool.

All exceptions here carry an explicit, actionable message. The goal is that
a real-world run against a real Jira instance never fails with a bare
KeyError/IndexError - every place where we read an assumed field name or
JSON shape is wrapped so the user is told exactly which field was expected,
where, and what to do about it.
"""
from __future__ import annotations


class JiraReportError(Exception):
    """Base class for all errors raised by this tool."""


class JiraAuthError(JiraReportError):
    """Raised on HTTP 401/403 responses from the Jira API."""

    def __init__(self, status_code: int, url: str, body: str = ""):
        self.status_code = status_code
        self.url = url
        message = (
            f"Authentication failed ({status_code}) calling {url}.\n"
            "Check that JIRA_EMAIL / JIRA_API_TOKEN / JIRA_BASE_URL are correct.\n"
            "- JIRA_EMAIL must be the Atlassian account email (not the API token owner's username).\n"
            "- JIRA_API_TOKEN must be a valid, non-revoked API token "
            "(create one at https://id.atlassian.com/manage-profile/security/api-tokens).\n"
            "- JIRA_BASE_URL must be the site root, e.g. https://your-domain.atlassian.net "
            "(no trailing /rest/... path).\n"
            + (f"Response body: {body[:500]}" if body else "")
        )
        super().__init__(message)


class JiraAPIError(JiraReportError):
    """Raised on any other unexpected non-2xx HTTP response."""

    def __init__(self, status_code: int, url: str, body: str = ""):
        self.status_code = status_code
        self.url = url
        message = (
            f"Jira API call failed: {status_code} on {url}.\n"
            + (f"Response body: {body[:1000]}" if body else "")
        )
        super().__init__(message)


class JiraFieldNotFoundError(JiraReportError):
    """Raised when a field we depend on cannot be located.

    Used for: the Story Points / Estimation custom field, the "Blocks"
    issue link type, or any other configuration-dependent lookup that
    varies from one Jira instance/project to another.
    """

    def __init__(self, what: str, searched_for: str, available: list[str] | None = None,
                 hint: str = ""):
        available = available or []
        message = (
            f"Could not find {what}: looked for {searched_for!r}.\n"
            + (f"Available options on this instance: {', '.join(available[:50])}\n"
               if available else "")
            + (hint or "")
        )
        super().__init__(message)


class JiraResponseFormatError(JiraReportError):
    """Raised when a Jira JSON response does not have the shape this code
    assumes (based on documented, stable Jira Cloud REST API v3 / Agile API
    1.0 structures). This is the error you should expect to see first if
    your real instance returns something different from what was assumed
    during development (no live instance was reachable while writing this
    tool - see README "Known assumptions to validate").
    """

    def __init__(self, context: str, expected_path: str, issue_key: str | None = None,
                 raw_snippet: str = ""):
        message = (
            f"Unexpected Jira response shape while {context}.\n"
            f"Expected to find: {expected_path}\n"
            + (f"Issue: {issue_key}\n" if issue_key else "")
            + (f"Got: {raw_snippet[:500]}\n" if raw_snippet else "")
            + "This usually means this Jira instance/project returns a different "
              "JSON shape than assumed. See README 'Known assumptions to validate'."
        )
        super().__init__(message)


class DependencyCycleError(JiraReportError):
    """Raised when the 'Blocks' dependency graph contains a cycle, which
    makes a topological sort (and therefore the Gantt ordering) impossible."""

    def __init__(self, cycle_keys: list[str]):
        self.cycle_keys = cycle_keys
        message = (
            "Circular dependency detected among issues - cannot compute a "
            "topological order for the Gantt chart.\n"
            f"Issues involved (as reported by graphlib): {', '.join(cycle_keys)}\n"
            "Fix the 'Blocks' / 'is blocked by' links in Jira, or exclude one "
            "of these issues from the report."
        )
        super().__init__(message)
