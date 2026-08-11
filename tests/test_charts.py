from jira_report.charts import compute_burnup_series, plot_burnup, plot_gantt
from jira_report.mock import build_mock_issues


def test_plot_gantt_writes_a_png(tmp_path):
    issues = build_mock_issues()
    path = plot_gantt(issues, tmp_path, dpi=200)
    assert path.exists()
    assert path.suffix == ".png"
    assert path.stat().st_size > 1000
    assert path.parent == tmp_path


def test_plot_gantt_skips_issues_without_sprint_dates(tmp_path, capsys):
    issues = build_mock_issues()
    issues[0].sprint_start = None
    issues[0].sprint_end = None

    path = plot_gantt(issues, tmp_path, dpi=200)

    assert path.exists()
    captured = capsys.readouterr()
    assert issues[0].key in captured.out


def test_plot_burnup_writes_a_png(tmp_path):
    issues = build_mock_issues()
    path = plot_burnup(issues, tmp_path, dpi=200)
    assert path.exists()
    assert path.stat().st_size > 1000


def test_compute_burnup_series_is_cumulative_and_ordered():
    issues = build_mock_issues()
    rows = compute_burnup_series(issues)

    sprint_names = [row["sprint_name"] for row in rows]
    assert sprint_names == sorted(set(i.sprint_name for i in issues),
                                  key=lambda name: next(i.sprint_start for i in issues if i.sprint_name == name))

    # Cumulative totals must be non-decreasing.
    totals = [row["cumulative_total"] for row in rows]
    assert totals == sorted(totals)

    done = [row["cumulative_done"] for row in rows]
    assert done == sorted(done)
    assert all(d <= t for d, t in zip(done, totals))


def test_compute_burnup_series_empty_when_no_sprint_issues():
    assert compute_burnup_series([]) == []
