import pytest

from jira_report.errors import JiraFieldNotFoundError
from jira_report.fields import discover_points_field


def test_discovers_estimation_field_by_default(load_fixture):
    field_list = load_fixture("field_list.json")
    field_id, field_name = discover_points_field(field_list)
    assert field_id == "customfield_10016"
    assert field_name == "Estimation"


def test_override_name_takes_priority(load_fixture):
    field_list = load_fixture("field_list.json")
    # "Sprint" exists in the fixture but would never be picked by the default
    # heuristics - proves the override is honored verbatim.
    field_id, field_name = discover_points_field(field_list, override_name="Sprint")
    assert field_id == "customfield_10020"
    assert field_name == "Sprint"


def test_override_name_not_found_lists_available(load_fixture):
    field_list = load_fixture("field_list.json")
    with pytest.raises(JiraFieldNotFoundError) as exc_info:
        discover_points_field(field_list, override_name="Nonexistent Field")
    message = str(exc_info.value)
    assert "Nonexistent Field" in message
    assert "Estimation" in message  # available fields listed to guide the user


def test_falls_back_to_story_point_substring_match(load_fixture):
    field_list = load_fixture("field_list_no_estimation.json")
    field_list = field_list + [{
        "id": "customfield_10050",
        "name": "Story point estimate",
        "custom": True,
    }]
    field_id, field_name = discover_points_field(field_list)
    assert field_id == "customfield_10050"
    assert field_name == "Story point estimate"


def test_raises_with_actionable_hint_when_nothing_matches(load_fixture):
    field_list = load_fixture("field_list_no_estimation.json")
    with pytest.raises(JiraFieldNotFoundError) as exc_info:
        discover_points_field(field_list)
    message = str(exc_info.value)
    assert "--points-field-name" in message
    assert "Budget" in message  # available fields listed
