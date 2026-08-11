"""Discovery of the Story Points / Estimation custom field.

Jira Cloud does not use a stable, cross-instance field id for story points:
it is always a `customfield_XXXXX` whose numeric suffix is assigned per
instance. The only reliable way to find it is to fetch GET /rest/api/3/field
(a flat list of {"id", "name", "custom", ...}) and match on the human-readable
`name`, which is instance/project-configuration dependent too - hence the
--points-field-name CLI override and the fallback heuristics below.
"""
from __future__ import annotations

from jira_report.errors import JiraFieldNotFoundError

#: Priority order when no --points-field-name override is given: first try
#: an exact (case-insensitive) name match, then a substring match.
_DEFAULT_EXACT_NAMES = ("Estimation",)
_DEFAULT_SUBSTRING_FALLBACK = "story point"


def discover_points_field(field_list: list[dict], override_name: str | None = None) -> tuple[str, str]:
    """Given the deserialized JSON array from GET /rest/api/3/field, return
    (field_id, field_name) for the points field to use.

    Resolution order:
      1. `override_name` (--points-field-name), matched case-insensitively
         against the exact field name.
      2. A field named exactly "Estimation" (case-insensitive).
      3. A field whose name contains "story point" (case-insensitive).

    Raises JiraFieldNotFoundError, listing every available custom field name,
    if none of the above match - this is meant to point straight at the CLI
    flag to use rather than requiring a code change.
    """
    if not isinstance(field_list, list):
        raise JiraFieldNotFoundError(
            what="the points field (GET /rest/api/3/field did not return a list)",
            searched_for=override_name or "Estimation / *story point*",
            hint="GET /rest/api/3/field is expected to return a JSON array. "
                 "Check the raw response - the API shape may differ from what "
                 "this tool assumes.",
        )

    custom_fields = [f for f in field_list if isinstance(f, dict) and f.get("name")]
    available_names = [f["name"] for f in custom_fields]

    if override_name:
        for f in custom_fields:
            if f["name"].strip().lower() == override_name.strip().lower():
                return f.get("id") or f.get("key"), f["name"]
        raise JiraFieldNotFoundError(
            what="the points field",
            searched_for=override_name,
            available=available_names,
            hint="No field matches --points-field-name exactly. Pick one of the "
                 "available names above and pass it verbatim via --points-field-name.",
        )

    for exact_name in _DEFAULT_EXACT_NAMES:
        for f in custom_fields:
            if f["name"].strip().lower() == exact_name.lower():
                return f.get("id") or f.get("key"), f["name"]

    for f in custom_fields:
        if _DEFAULT_SUBSTRING_FALLBACK in f["name"].strip().lower():
            return f.get("id") or f.get("key"), f["name"]

    raise JiraFieldNotFoundError(
        what="the points field",
        searched_for=f"{_DEFAULT_EXACT_NAMES!r} (exact) or *{_DEFAULT_SUBSTRING_FALLBACK}* (substring)",
        available=available_names,
        hint="Pass --points-field-name '<exact field name>' to point this tool "
             "at the right custom field for this instance/project.",
    )
