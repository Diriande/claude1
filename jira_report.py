#!/usr/bin/env python3
"""Entry point: python jira_report.py --board-id 42 --sprints 3,4 --output ./out/"""
import sys

from jira_report.cli import main

if __name__ == "__main__":
    sys.exit(main())
