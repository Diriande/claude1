import datetime as dt

import pytest

from jira_report.errors import DependencyCycleError
from jira_report.models import Issue
from jira_report.scheduling import order_issues_for_gantt, topological_rank


def make_issue(key, depends_on=None, sprint_start=None) -> Issue:
    return Issue(
        key=key, summary=key, points=1.0, status="To Do", progress=0.0,
        sprint_name="Sprint 1", sprint_start=sprint_start, sprint_end=sprint_start,
        depends_on=depends_on or [],
    )


def test_topological_rank_respects_dependencies():
    a = make_issue("A")
    b = make_issue("B", depends_on=["A"])
    c = make_issue("C", depends_on=["B"])

    ranks = topological_rank([a, b, c])
    assert ranks["A"] < ranks["B"] < ranks["C"]


def test_diamond_dependency_does_not_force_order_between_siblings():
    """B and C both depend on A but not on each other: their relative rank
    should not be forced by the algorithm (either order is valid), but both
    must come after A and before D."""
    a = make_issue("A")
    b = make_issue("B", depends_on=["A"])
    c = make_issue("C", depends_on=["A"])
    d = make_issue("D", depends_on=["B", "C"])

    ranks = topological_rank([a, b, c, d])
    assert ranks["A"] < ranks["B"]
    assert ranks["A"] < ranks["C"]
    assert ranks["B"] < ranks["D"]
    assert ranks["C"] < ranks["D"]


def test_dependency_outside_known_set_is_ignored_not_an_error():
    b = make_issue("B", depends_on=["SOME-OTHER-PROJECT-1"])
    ranks = topological_rank([b])
    assert "B" in ranks


def test_cycle_raises_explicit_error():
    a = make_issue("A", depends_on=["B"])
    b = make_issue("B", depends_on=["A"])
    with pytest.raises(DependencyCycleError):
        topological_rank([a, b])


def test_order_issues_for_gantt_groups_by_sprint_start_then_dependency():
    sprint1 = dt.date(2026, 7, 7)
    sprint2 = dt.date(2026, 7, 21)

    a = make_issue("A", sprint_start=sprint1)
    b = make_issue("B", depends_on=["A"], sprint_start=sprint2)
    c = make_issue("C", sprint_start=sprint1)

    ordered = order_issues_for_gantt([b, a, c])
    ordered_keys = [i.key for i in ordered]

    assert ordered_keys.index("A") < ordered_keys.index("B")
    # Sprint 1 issues (A, C) both come before the Sprint 2 issue (B).
    assert ordered_keys.index("B") == 2
