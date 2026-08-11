"""Domain model used by the rest of the tool, independent of Jira's JSON shapes."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


#: Default mapping from a Jira status *category* (not the raw status name,
#: which is free text and per-workflow) to a completion fraction used for
#: both the Gantt fill and the burnup. Statuses are matched case-insensitively
#: against this dict first (exact status name); anything unmatched falls back
#: to the statusCategory-based DEFAULT_CATEGORY_PROGRESS in parsing.py.
DEFAULT_STATUS_PROGRESS: dict[str, float] = {
    "to do": 0.0,
    "open": 0.0,
    "backlog": 0.0,
    "in progress": 0.5,
    "in review": 0.5,
    "done": 1.0,
    "closed": 1.0,
    "resolved": 1.0,
}


@dataclass
class Issue:
    key: str
    summary: str
    points: float
    status: str
    progress: float  # 0.0 - 1.0, derived from `status` via a status->progress map
    sprint_name: str | None
    sprint_start: date | None
    sprint_end: date | None
    depends_on: list[str] = field(default_factory=list)


@dataclass
class Sprint:
    id: int
    name: str
    state: str | None
    start: date | None
    end: date | None
