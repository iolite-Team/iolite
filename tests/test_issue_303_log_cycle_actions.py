"""Acceptance tests for issue #303: agent cycle log format.

Goal:
  Implement a logger that emits agent cycle log lines of the shape:

      <ts> INFO agent future-<n>: cycle produced <n> action(s): <action>; <action>; ...

  Each cycle log records the timestamp, agent name, number of actions, and a
  semicolon-separated list of human-readable actions (for example
  "updated iolite-Team/iolite" or
  "iolite-Team/iolite#113: commit failed on feat/113-...").

Acceptance criteria:
- A cycle log line renders the timestamp as ``YYYY-MM-DD HH:MM:SS``.
- The log level is always ``INFO``.
- The agent name is rendered as ``agent future-<n>``.
- The action count matches the number of action strings provided.
- Actions are joined with ``; `` (semicolon + space).
- A single action produces a well-formed line with no trailing separator.
- An empty action list produces a line with an empty action list.
- ``utc_now`` returns a whole-second UTC timestamp.

Run with: /usr/bin/python3 -m pytest -q
"""

from __future__ import annotations

from datetime import datetime, timezone

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))

from logger import format_cycle_log, utc_now  # noqa: E402


FIXED_TS = datetime(2027, 1, 1, 10, 42, 0, tzinfo=timezone.utc)


def test_renders_timestamp_as_yyyy_mm_dd_hh_mm_ss() -> None:
    line = format_cycle_log(FIXED_TS, "future-1", 1, ["updated iolite-Team/iolite"])
    assert line.startswith("2027-01-01 10:42:00 INFO")


def test_log_level_is_info() -> None:
    line = format_cycle_log(FIXED_TS, "future-1", 1, ["updated iolite-Team/iolite"])
    assert " INFO " in line


def test_agent_name_is_agent_future_n() -> None:
    line = format_cycle_log(FIXED_TS, "future-1", 1, ["updated iolite-Team/iolite"])
    assert "agent future-1:" in line


def test_action_count_matches_provided_count() -> None:
    line = format_cycle_log(FIXED_TS, "future-1", 9, [
        "updated iolite-Team/iolite",
        "updated iolite-Team/agentic-loop",
        "updated iolite-Team/twitterslop",
        "updated iolite-Team/agentic-loop-tui",
        "updated iolite-Team/agentic-loop-webapp",
        "updated iolite-Team/iolite-js-runtime",
        "updated iolite-Team/iolite-pm",
        "iolite-Team/iolite#113: commit failed on feat/113-define-iol-output-mapping-to-html-css",
        "updated iolite-Team/extra-repo",
    ])
    assert "cycle produced 9 action(s):" in line


def test_actions_are_joined_with_semicolon_space() -> None:
    line = format_cycle_log(
        FIXED_TS, "future-2", 2,
        ["updated iolite-Team/iolite", "updated iolite-Team/agentic-loop"],
    )
    assert "updated iolite-Team/iolite; updated iolite-Team/agentic-loop" in line


def test_single_action_has_no_trailing_separator() -> None:
    line = format_cycle_log(FIXED_TS, "future-3", 1, ["updated iolite-Team/iolite"])
    assert line.endswith("updated iolite-Team/iolite")
    assert "; " not in line.split("action(s): ", 1)[1]


def test_empty_action_list_renders_empty_action_section() -> None:
    line = format_cycle_log(FIXED_TS, "future-4", 0, [])
    assert line == "2027-01-01 10:42:00 INFO agent future-4: cycle produced 0 action(s): "


def test_multiple_actions_match_example_excerpt() -> None:
    line = format_cycle_log(FIXED_TS, "future-1", 8, [
        "updated iolite-Team/iolite",
        "updated iolite-Team/agentic-loop",
        "updated iolite-Team/twitterslop",
        "updated iolite-Team/agentic-loop-tui",
        "updated iolite-Team/agentic-loop-webapp",
        "updated iolite-Team/iolite-js-runtime",
        "updated iolite-Team/iolite-pm",
        "iolite-Team/iolite#113: commit failed on feat/113-define-iol-output-mapping-to-html-css",
    ])
    expected = (
        "2027-01-01 10:42:00 INFO agent future-1: cycle produced 8 action(s): "
        "updated iolite-Team/iolite; updated iolite-Team/agentic-loop; "
        "updated iolite-Team/twitterslop; updated iolite-Team/agentic-loop-tui; "
        "updated iolite-Team/agentic-loop-webapp; updated iolite-Team/iolite-js-runtime; "
        "updated iolite-Team/iolite-pm; "
        "iolite-Team/iolite#113: commit failed on feat/113-define-iol-output-mapping-to-html-css"
    )
    assert line == expected


def test_utc_now_returns_whole_second_utc() -> None:
    now = utc_now()
    assert now.tzinfo is not None
    assert now.microsecond == 0
    assert now.tzinfo == timezone.utc
    # Should be close to the actual current time (within a few seconds).
    delta = abs((datetime.now(timezone.utc).replace(microsecond=0) - now).total_seconds())
    assert delta < 5
