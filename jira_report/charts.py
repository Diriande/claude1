"""Gantt and burnup chart rendering with matplotlib, exported as PNG.

Uses the non-interactive "Agg" backend explicitly, so this runs headless
(no display, no browser) - the reason this tool uses matplotlib instead of
plotly+kaleido in the first place.

Gantt model: since Jira issues (via the Agile API) don't carry a reliable
per-issue start/end date, each issue's bar spans its *sprint's* start/end
dates, with a green portion (proportional to `issue.progress`) followed by
a gray "remaining" portion. Issues in the same sprint therefore naturally
overlap in time rather than being forced into an artificial sequence -
this is intentional (see jira_report/scheduling.py docstring).
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

from jira_report.models import Issue  # noqa: E402
from jira_report.scheduling import order_issues_for_gantt  # noqa: E402

DONE_COLOR = "#2e7d32"
REMAINING_COLOR = "#b0b0b0"
MIN_DPI = 200


def _today_str() -> str:
    return dt.date.today().isoformat()


def plot_gantt(issues: list[Issue], output_dir: str | Path, dpi: int = MIN_DPI) -> Path:
    """Render the dependency-ordered, sprint-grouped Gantt chart to a PNG file
    and return its path. Issues without both a sprint start and end date are
    skipped (can't be placed on a date axis) and reported via a printed
    warning rather than silently dropped."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ordered = order_issues_for_gantt(issues)
    plottable = [i for i in ordered if i.sprint_start and i.sprint_end]
    skipped = [i.key for i in ordered if not (i.sprint_start and i.sprint_end)]
    if skipped:
        print(f"[jira_report] Skipping {len(skipped)} issue(s) with no sprint "
              f"start/end date, not shown on the Gantt: {', '.join(skipped)}")

    fig_height = max(2.5, 0.45 * len(plottable) + 1.5)
    fig, ax = plt.subplots(figsize=(13, fig_height))

    y_positions = []
    y_labels = []
    n = len(plottable)
    for idx, issue in enumerate(plottable):
        y = n - idx  # first issue (earliest sprint / topo order) rendered at the top
        start = mdates.date2num(issue.sprint_start)
        end = mdates.date2num(issue.sprint_end + dt.timedelta(days=1))
        duration = end - start
        done_width = duration * max(0.0, min(1.0, issue.progress))

        ax.barh(y, done_width, left=start, height=0.6, color=DONE_COLOR, edgecolor="none")
        ax.barh(y, duration - done_width, left=start + done_width, height=0.6,
                color=REMAINING_COLOR, edgecolor="none")

        y_positions.append(y)
        y_labels.append(f"{issue.key}: {issue.summary}"[:60])

    # Sprint boundary guide lines.
    sprint_bounds = sorted({issue.sprint_start for issue in plottable if issue.sprint_start})
    for bound in sprint_bounds:
        ax.axvline(mdates.date2num(bound), color="#888888", linestyle="--", linewidth=0.6, alpha=0.6)

    ax.set_yticks(y_positions)
    ax.set_yticklabels(y_labels, fontsize=8)
    ax.set_ylim(0, n + 1)

    ax.xaxis_date()
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
    fig.autofmt_xdate()

    ax.set_xlabel("Date")
    ax.set_title("Gantt - suivi sprint / PI")
    ax.grid(axis="x", linestyle="--", alpha=0.3)

    fig.tight_layout()
    path = output_dir / f"gantt_{_today_str()}.png"
    fig.savefig(path, dpi=dpi)
    plt.close(fig)
    return path


def compute_burnup_series(issues: list[Issue]) -> list[dict]:
    """Group issues by sprint (ordered by sprint start date) and compute the
    cumulative total scope and cumulative completed points per sprint."""
    by_sprint: dict[tuple, dict] = {}
    for issue in issues:
        if issue.sprint_name is None:
            continue
        sort_key = (issue.sprint_start or dt.date.min, issue.sprint_name)
        entry = by_sprint.setdefault(sort_key, {
            "sprint_name": issue.sprint_name,
            "sprint_end": issue.sprint_end,
            "total": 0.0,
            "done": 0.0,
        })
        entry["total"] += issue.points
        entry["done"] += issue.points * max(0.0, min(1.0, issue.progress))
        if issue.sprint_end and (entry["sprint_end"] is None or issue.sprint_end > entry["sprint_end"]):
            entry["sprint_end"] = issue.sprint_end

    ordered_keys = sorted(by_sprint.keys())
    cumulative_total = 0.0
    cumulative_done = 0.0
    rows = []
    for sort_key in ordered_keys:
        data = by_sprint[sort_key]
        cumulative_total += data["total"]
        cumulative_done += data["done"]
        rows.append({
            "sprint_name": data["sprint_name"],
            "sprint_end": data["sprint_end"],
            "cumulative_total": cumulative_total,
            "cumulative_done": cumulative_done,
        })
    return rows


def plot_burnup(issues: list[Issue], output_dir: str | Path, dpi: int = MIN_DPI) -> Path:
    """Render the burnup chart (cumulative points done vs. total scope, per
    sprint) to a PNG file and return its path.

    The "prevu" (planned/ideal) line is only drawn when it can be computed
    from at least two sprints of data (a straight line from 0 to the final
    total scope) - Jira's basic issue/sprint APIs don't expose a distinct
    "originally committed" scope, so this is the best available proxy for a
    planned trajectory. With fewer than two sprints it is omitted rather than
    drawn misleadingly.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = compute_burnup_series(issues)
    fig, ax = plt.subplots(figsize=(10, 6))

    if not rows:
        print("[jira_report] No sprint-attributed issues with points found; "
              "burnup chart will be empty.")
    else:
        x = list(range(len(rows)))
        labels = [row["sprint_name"] for row in rows]
        totals = [row["cumulative_total"] for row in rows]
        done = [row["cumulative_done"] for row in rows]

        ax.plot(x, totals, color="#455a64", linestyle="--", marker="o", label="Perimetre total (cumule)")
        ax.plot(x, done, color=DONE_COLOR, linestyle="-", marker="o", label="Realise (cumule)")

        if len(rows) >= 2 and totals[-1] > 0:
            planned = [totals[-1] * i / (len(rows) - 1) for i in range(len(rows))]
            ax.plot(x, planned, color="#1565c0", linestyle=":", marker=None, label="Prevu (ideal)")

        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=30, ha="right")

    ax.set_ylabel("Points")
    ax.set_title("Burnup - suivi sprint / PI")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.legend()

    fig.tight_layout()
    path = output_dir / f"burnup_{_today_str()}.png"
    fig.savefig(path, dpi=dpi)
    plt.close(fig)
    return path
