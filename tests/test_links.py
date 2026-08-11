import pytest

from jira_report.errors import JiraFieldNotFoundError
from jira_report.links import discover_block_link_type, extract_depends_on


def test_discovers_blocks_link_type_by_default(load_fixture):
    link_types = load_fixture("issue_link_types.json")
    block_type = discover_block_link_type(link_types)
    assert block_type["name"] == "Blocks"
    assert block_type["inward"] == "is blocked by"


def test_override_name(load_fixture):
    link_types = load_fixture("issue_link_types.json")
    block_type = discover_block_link_type(link_types, override_name="Duplicate")
    assert block_type["id"] == "10002"


def test_raises_when_no_block_type_found():
    link_types = {"issueLinkTypes": [
        {"id": "1", "name": "Relates", "inward": "relates to", "outward": "relates to"},
    ]}
    with pytest.raises(JiraFieldNotFoundError):
        discover_block_link_type(link_types)


def test_raises_when_top_level_shape_is_unexpected():
    with pytest.raises(JiraFieldNotFoundError):
        discover_block_link_type({"unexpectedKey": []})


def test_extract_depends_on_from_inward_issue_of_block_type(load_fixture):
    sprint_issues = load_fixture("sprint_issues.json")
    link_types = load_fixture("issue_link_types.json")
    block_type = discover_block_link_type(link_types)

    proj2 = sprint_issues["issues"][1]
    assert proj2["key"] == "PROJ-2"

    depends_on = extract_depends_on(proj2, block_type)
    # PROJ-2 is blocked by PROJ-1 (Blocks/inwardIssue) and has an unrelated
    # Cloners/outwardIssue link that must NOT show up as a dependency.
    assert depends_on == ["PROJ-1"]


def test_extract_depends_on_ignores_outward_blocks_link(load_fixture):
    sprint_issues = load_fixture("sprint_issues.json")
    link_types = load_fixture("issue_link_types.json")
    block_type = discover_block_link_type(link_types)

    proj1 = sprint_issues["issues"][0]
    assert proj1["key"] == "PROJ-1"

    # PROJ-1 *blocks* PROJ-2 (outwardIssue) - that is not a dependency of PROJ-1.
    depends_on = extract_depends_on(proj1, block_type)
    assert depends_on == []


def test_extract_depends_on_missing_issuelinks_is_not_an_error():
    issue = {"key": "PROJ-99", "fields": {"summary": "No links here"}}
    block_type = {"id": "10000", "name": "Blocks"}
    assert extract_depends_on(issue, block_type) == []
