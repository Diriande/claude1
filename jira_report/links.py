"""Discovery of the 'Blocks' issue link type, and extraction of dependency
edges from an issue's `issuelinks` field.

Jira Cloud link type *names* are configurable per instance (Jira ships
"Blocks" by default, but instances can rename or add link types), so this
never hardcodes a link type id - it is looked up via
GET /rest/api/3/issueLinkType and matched by name.

issuelinks semantics (documented, stable Jira Cloud REST API v3 shape):
each entry in `fields.issuelinks` looks like either

    {"type": {"id", "name", "inward", "outward"}, "inwardIssue": {"key": ...}}
    {"type": {"id", "name", "inward", "outward"}, "outwardIssue": {"key": ...}}

The presence of "inwardIssue" means the relationship reads as
"<this issue> <type.inward> <inwardIssue>". For the "Blocks" type, `inward`
is "is blocked by", so an "inwardIssue" entry of type Blocks means *this*
issue depends on that inward issue. An "outwardIssue" entry of type Blocks
means *this* issue blocks the other one (i.e. a dependency in the other
direction, tracked when we process that other issue instead).
"""
from __future__ import annotations

from jira_report.errors import JiraFieldNotFoundError

_DEFAULT_NAME = "blocks"


def discover_block_link_type(issue_link_types_response: dict, override_name: str | None = None) -> dict:
    """Given the deserialized JSON from GET /rest/api/3/issueLinkType, return
    the link type dict ({"id", "name", "inward", "outward"}) to treat as the
    "Blocks" dependency relationship.

    Resolution order:
      1. `override_name`, matched case-insensitively against `name`.
      2. A link type named exactly "Blocks" (case-insensitive).
      3. A link type whose `inward` or `outward` phrase contains "block".
    """
    link_types = issue_link_types_response.get("issueLinkTypes")
    if link_types is None:
        raise JiraFieldNotFoundError(
            what="the issue link type list (GET /rest/api/3/issueLinkType)",
            searched_for="'issueLinkTypes' key in the response",
            hint=f"Got top-level keys: {list(issue_link_types_response.keys())}. "
                 "The API response shape may differ from what this tool assumes.",
        )

    available_names = [lt.get("name", "") for lt in link_types]

    if override_name:
        for lt in link_types:
            if lt.get("name", "").strip().lower() == override_name.strip().lower():
                return lt
        raise JiraFieldNotFoundError(
            what="the 'Blocks' issue link type",
            searched_for=override_name,
            available=available_names,
            hint="No issue link type matches the given override name exactly.",
        )

    for lt in link_types:
        if lt.get("name", "").strip().lower() == _DEFAULT_NAME:
            return lt

    for lt in link_types:
        inward = lt.get("inward", "").lower()
        outward = lt.get("outward", "").lower()
        if "block" in inward or "block" in outward:
            return lt

    raise JiraFieldNotFoundError(
        what="the 'Blocks' issue link type",
        searched_for="'Blocks' (exact) or any type with 'block' in inward/outward phrasing",
        available=available_names,
        hint="This Jira instance may use a differently named link type for "
             "dependencies. Pass its exact name via --block-link-type-name.",
    )


def extract_depends_on(issue_json: dict, block_link_type: dict) -> list[str]:
    """Given a single issue resource (as returned inside the "issues" array
    of GET /rest/agile/1.0/sprint/{id}/issue, i.e. {"key": ..., "fields": {...}})
    and the block link type dict from discover_block_link_type, return the
    list of issue keys this issue depends on (is blocked by).

    Missing `issuelinks` is treated as "no dependencies" (a very common and
    valid case), not an error. A malformed individual link entry raises
    JiraResponseFormatError-free but is simply skipped defensively only when
    it's missing the expected sub-keys - anything else is a genuine assumption
    mismatch that should surface, so we let a KeyError-free explicit check do it.
    """
    fields = issue_json.get("fields") or {}
    issuelinks = fields.get("issuelinks", [])

    block_type_id = block_link_type.get("id")
    block_type_name = block_link_type.get("name", "").strip().lower()

    depends_on: list[str] = []
    for link in issuelinks:
        link_type = link.get("type", {})
        is_block_type = (
            (block_type_id is not None and link_type.get("id") == block_type_id)
            or link_type.get("name", "").strip().lower() == block_type_name
        )
        if not is_block_type:
            continue
        inward_issue = link.get("inwardIssue")
        if inward_issue and inward_issue.get("key"):
            depends_on.append(inward_issue["key"])
    return depends_on
