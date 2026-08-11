"""Loads Jira connection settings from environment variables / a .env file.

Precedence: real environment variables always win; a .env file (if present)
only fills in variables that are not already set in the environment.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

REQUIRED_VARS = ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN")


@dataclass
class JiraConfig:
    base_url: str
    email: str
    api_token: str


class MissingConfigError(Exception):
    def __init__(self, missing: list[str]):
        message = (
            "Missing required configuration: " + ", ".join(missing) + ".\n"
            "Set these as environment variables, or put them in a .env file "
            "in the current directory:\n"
            "  JIRA_BASE_URL=https://your-domain.atlassian.net\n"
            "  JIRA_EMAIL=you@example.com\n"
            "  JIRA_API_TOKEN=your-api-token\n"
            "Create an API token at "
            "https://id.atlassian.com/manage-profile/security/api-tokens"
        )
        super().__init__(message)


def load_config(dotenv_path: str | None = None) -> JiraConfig:
    load_dotenv(dotenv_path=dotenv_path, override=False)

    values = {name: os.environ.get(name) for name in REQUIRED_VARS}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise MissingConfigError(missing)

    base_url = values["JIRA_BASE_URL"].rstrip("/")
    return JiraConfig(base_url=base_url, email=values["JIRA_EMAIL"], api_token=values["JIRA_API_TOKEN"])
