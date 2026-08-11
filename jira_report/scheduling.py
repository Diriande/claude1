"""Ordering of issues for the Gantt chart: grouped by sprint, then by
dependency order within/across that grouping - using graphlib.TopologicalSorter
(stdlib) rather than a hand-rolled algorithm.

Deliberately does NOT force a strict sequence between issues that merely
share a common dependency but don't depend on each other: two such issues
get the same (or an arbitrary relative) rank and are free to render with
overlapping time spans in the Gantt. Forcing an artificial total order there
was the specific Excel/openpyxl pitfall this tool is meant to avoid.
"""
from __future__ import annotations

from datetime import date
from graphlib import CycleError, TopologicalSorter

from jira_report.errors import DependencyCycleError
from jira_report.models import Issue


def topological_rank(issues: list[Issue]) -> dict[str, int]:
    """Return {issue_key: rank} consistent with a topological order of the
    'depends_on' graph restricted to the given issues (dependencies pointing
    outside this set are ignored for ranking purposes - the referenced issue
    simply isn't part of this report's scope)."""
    known_keys = {issue.key for issue in issues}
    graph = {issue.key: [dep for dep in issue.depends_on if dep in known_keys] for issue in issues}

    ts = TopologicalSorter(graph)
    try:
        order = list(ts.static_order())
    except CycleError as exc:
        cycle = exc.args[1] if len(exc.args) > 1 else []
        raise DependencyCycleError(list(cycle)) from exc

    return {key: rank for rank, key in enumerate(order)}


def order_issues_for_gantt(issues: list[Issue]) -> list[Issue]:
    """Sort issues by sprint start date first, then by topological rank
    within/across sprints, as required for the Gantt's vertical axis."""
    ranks = topological_rank(issues)

    def sort_key(issue: Issue) -> tuple[date, int]:
        return (issue.sprint_start or date.min, ranks.get(issue.key, 0))

    return sorted(issues, key=sort_key)
