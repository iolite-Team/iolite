"""Agent cycle log formatter.

Produces log lines of the shape:

    <ts> INFO agent future-<n>: cycle produced <n> action(s): <action>; <action>; ...

Each action is a short human-readable string describing what the agent did
during one cycle (for example "updated iolite-Team/iolite" or
"iolite-Team/iolite#113: commit failed on feat/113-...").

The module is dependency-free and uses only the Python standard library.
"""

from __future__ import annotations

from datetime import datetime, timezone


def format_cycle_log(
    ts: datetime,
    agent: str,
    action_count: int,
    actions: list[str],
) -> str:
    """Format a single agent-cycle log line.

    Args:
        ts: Timestamp of the cycle (rendered as ``YYYY-MM-DD HH:MM:SS``).
        agent: Agent identifier, e.g. ``future-1``.
        action_count: Number of actions produced in the cycle.
        actions: Human-readable action strings, in order.

    Returns:
        A single log line, without a trailing newline.
    """
    stamp = ts.strftime("%Y-%m-%d %H:%M:%S")
    body = "; ".join(actions)
    return f"{stamp} INFO agent {agent}: cycle produced {action_count} action(s): {body}"


def utc_now() -> datetime:
    """Return the current UTC time, suitable for :func:`format_cycle_log`."""
    return datetime.now(timezone.utc).replace(microsecond=0)
