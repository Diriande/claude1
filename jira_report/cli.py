"""Command-line entry point.

    python jira_report.py --board-id 42 --sprints 3,4 --output ./out/
    python jira_report.py --check-auth
    python jira_report.py --mock --output ./out/
"""
from __future__ import annotations

import argparse
import json
import sys

import requests

from jira_report.api_client import (
    get_board_sprints,
    get_field_list,
    get_issue_link_types,
    get_myself,
    get_sprint,
    get_sprint_issues,
    make_session,
)
from jira_report.charts import plot_burnup, plot_gantt
from jira_report.config import MissingConfigError, load_config
from jira_report.errors import JiraReportError
from jira_report.fields import discover_points_field
from jira_report.links import discover_block_link_type
from jira_report.mock import build_mock_issues
from jira_report.models import DEFAULT_STATUS_PROGRESS, Issue
from jira_report.parsing import parse_issue, parse_sprint

MIN_DPI = 200


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jira_report.py",
        description="Generate a dependency-aware Gantt and a sprint/PI burnup "
                    "chart from Jira Cloud, exported as PNG.",
    )
    parser.add_argument("--board-id", type=int, help="Agile board id (required unless --mock/--check-auth)")
    parser.add_argument("--sprints", type=str, default=None,
                        help="Comma-separated sprint ids to include (default: the board's active+future sprints)")
    parser.add_argument("--jql", type=str, default=None,
                        help="Extra JQL filter applied within the selected sprint(s)")
    parser.add_argument("--output", type=str, default="./out/", help="Output directory for the PNG files")
    parser.add_argument("--dpi", type=int, default=MIN_DPI, help=f"PNG export resolution (minimum {MIN_DPI})")
    parser.add_argument("--points-field-name", type=str, default=None,
                        help="Exact name of the story points field, e.g. 'Estimation' "
                             "(overrides auto-discovery)")
    parser.add_argument("--block-link-type-name", type=str, default=None,
                        help="Exact name of the 'blocks' issue link type (overrides auto-discovery)")
    parser.add_argument("--status-map", type=str, default=None,
                        help="JSON object mapping status name -> progress fraction (0.0-1.0), "
                             "replaces the built-in default map entirely")
    parser.add_argument("--check-auth", action="store_true",
                        help="Only validate credentials and field discovery, then exit")
    parser.add_argument("--mock", action="store_true",
                        help="Use a built-in synthetic dataset instead of calling Jira")
    return parser


def _load_status_map(raw: str | None) -> dict[str, float]:
    if raw is None:
        return DEFAULT_STATUS_PROGRESS
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise JiraReportError(f"--status-map is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise JiraReportError("--status-map must be a JSON object of {status: progress}")
    return {str(k): float(v) for k, v in parsed.items()}


def run_check_auth(args: argparse.Namespace) -> int:
    config = load_config()
    session = make_session(config.email, config.api_token)

    me = get_myself(session, config.base_url)
    print(f"Auth OK: connected as {me.get('displayName', '?')} <{me.get('emailAddress', '?')}>")

    field_list = get_field_list(session, config.base_url)
    points_field_id, points_field_name = discover_points_field(field_list, args.points_field_name)
    print(f"Points field: '{points_field_name}' ({points_field_id})")

    link_types = get_issue_link_types(session, config.base_url)
    block_link_type = discover_block_link_type(link_types, args.block_link_type_name)
    print(f"Block link type: '{block_link_type.get('name')}' "
          f"(inward='{block_link_type.get('inward')}', outward='{block_link_type.get('outward')}')")

    print("Auth and field discovery successful. Safe to run the full report now.")
    return 0


def _collect_issues_from_jira(args: argparse.Namespace) -> list[Issue]:
    config = load_config()
    session = make_session(config.email, config.api_token)

    field_list = get_field_list(session, config.base_url)
    points_field_id, points_field_name = discover_points_field(field_list, args.points_field_name)

    link_types = get_issue_link_types(session, config.base_url)
    block_link_type = discover_block_link_type(link_types, args.block_link_type_name)

    status_progress_map = _load_status_map(args.status_map)

    if args.sprints:
        sprint_ids = [int(s.strip()) for s in args.sprints.split(",") if s.strip()]
    else:
        if not args.board_id:
            raise JiraReportError("--board-id is required when --sprints is not given")
        sprints = get_board_sprints(session, config.base_url, args.board_id, state="active,future")
        sprint_ids = [s["id"] for s in sprints]
        if not sprint_ids:
            raise JiraReportError(
                f"No active/future sprints found on board {args.board_id}. "
                "Pass --sprints explicitly to target closed sprints."
            )

    issues: list[Issue] = []
    for sprint_id in sprint_ids:
        sprint_json = get_sprint(session, config.base_url, sprint_id)
        sprint = parse_sprint(sprint_json)

        issue_fields = ["summary", "status", "issuelinks", points_field_id]
        issues_json = get_sprint_issues(session, config.base_url, sprint_id, jql=args.jql, fields=issue_fields)
        for issue_json in issues_json:
            issues.append(parse_issue(
                issue_json, points_field_id, points_field_name, block_link_type,
                sprint, status_progress_map,
            ))

    return issues


def run_report(args: argparse.Namespace) -> int:
    if args.mock:
        issues = build_mock_issues()
    else:
        if not args.board_id and not args.sprints:
            raise JiraReportError("Either --board-id or --sprints is required (or use --mock)")
        issues = _collect_issues_from_jira(args)

    dpi = max(args.dpi, MIN_DPI)
    gantt_path = plot_gantt(issues, args.output, dpi=dpi)
    burnup_path = plot_burnup(issues, args.output, dpi=dpi)

    print(f"Gantt written to {gantt_path}")
    print(f"Burnup written to {burnup_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        if args.check_auth:
            return run_check_auth(args)
        return run_report(args)
    except MissingConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except JiraReportError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except requests.exceptions.RequestException as exc:
        print(f"Network error while calling Jira: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
