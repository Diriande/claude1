"""Synthetic dataset used by --mock: lets the whole pipeline (scheduling,
Gantt, burnup) be exercised locally without Jira credentials or network
access. Deliberately includes a "diamond" dependency (two issues depending
on the same predecessor but not on each other) to demonstrate that such
issues are allowed to overlap in time on the Gantt rather than being forced
into an artificial sequence.
"""
from __future__ import annotations

import datetime as dt

from jira_report.models import Issue

_SPRINT_1 = ("Sprint 1", dt.date(2026, 7, 7), dt.date(2026, 7, 18))
_SPRINT_2 = ("Sprint 2", dt.date(2026, 7, 21), dt.date(2026, 8, 1))
_SPRINT_3 = ("Sprint 3", dt.date(2026, 8, 4), dt.date(2026, 8, 15))


def build_mock_issues() -> list[Issue]:
    return [
        Issue(
            key="PROJ-1", summary="Cadrage technique", points=3.0, status="Done",
            progress=1.0, sprint_name=_SPRINT_1[0], sprint_start=_SPRINT_1[1], sprint_end=_SPRINT_1[2],
            depends_on=[],
        ),
        Issue(
            key="PROJ-2", summary="API backend", points=8.0, status="Done",
            progress=1.0, sprint_name=_SPRINT_1[0], sprint_start=_SPRINT_1[1], sprint_end=_SPRINT_1[2],
            depends_on=["PROJ-1"],
        ),
        Issue(
            key="PROJ-3", summary="Schema base de donnees", points=5.0, status="In Progress",
            progress=0.5, sprint_name=_SPRINT_2[0], sprint_start=_SPRINT_2[1], sprint_end=_SPRINT_2[2],
            depends_on=["PROJ-1"],
        ),
        Issue(
            key="PROJ-4", summary="Maquettes UI", points=5.0, status="In Progress",
            progress=0.5, sprint_name=_SPRINT_2[0], sprint_start=_SPRINT_2[1], sprint_end=_SPRINT_2[2],
            depends_on=["PROJ-1"],
        ),
        Issue(
            key="PROJ-5", summary="Integration frontend/backend", points=8.0, status="To Do",
            progress=0.0, sprint_name=_SPRINT_2[0], sprint_start=_SPRINT_2[1], sprint_end=_SPRINT_2[2],
            depends_on=["PROJ-2", "PROJ-3"],
        ),
        Issue(
            key="PROJ-6", summary="Tests de charge", points=5.0, status="To Do",
            progress=0.0, sprint_name=_SPRINT_3[0], sprint_start=_SPRINT_3[1], sprint_end=_SPRINT_3[2],
            depends_on=["PROJ-5"],
        ),
        Issue(
            key="PROJ-7", summary="Documentation utilisateur", points=2.0, status="To Do",
            progress=0.0, sprint_name=_SPRINT_3[0], sprint_start=_SPRINT_3[1], sprint_end=_SPRINT_3[2],
            depends_on=["PROJ-4"],
        ),
    ]
