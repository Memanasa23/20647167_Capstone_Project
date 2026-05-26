"""NotificationSystem MCP Server.

Provides tools that the Compliance & Action Orchestrator Agent uses to
record the audit trail and dispatch notifications when a decision is
finalised.

Run:
    python -m mcp_servers.notification_system
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastmcp import FastMCP


LOG_PATH = Path(__file__).resolve().parent.parent / "logs" / "notifications.log"
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
_LOCK = threading.Lock()


mcp = FastMCP("NotificationSystem")


def _append(record: dict[str, Any]) -> None:
    with _LOCK:
        with LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, default=str) + "\n")


@mcp.tool
def open_case(applicant_id: str, classification: str) -> dict[str, Any]:
    """Open an audit case for this decision and return a case ID."""
    case_id = f"CASE-{uuid.uuid4().hex[:10].upper()}"
    record = {
        "event": "case_opened",
        "case_id": case_id,
        "applicant_id": applicant_id,
        "classification": classification,
        "timestamp": datetime.utcnow().isoformat(),
    }
    _append(record)
    return {"case_id": case_id, "timestamp": record["timestamp"]}


@mcp.tool
def send_notification(case_id: str, applicant_id: str, classification: str, message: str) -> dict[str, Any]:
    """Dispatch a notification to the applicant (simulated as a log append)."""
    record = {
        "event": "notification_sent",
        "case_id": case_id,
        "applicant_id": applicant_id,
        "classification": classification,
        "message": message,
        "channel": "email+sms",
        "timestamp": datetime.utcnow().isoformat(),
    }
    _append(record)
    return {"notification_sent": True, "channel": record["channel"], "timestamp": record["timestamp"]}


@mcp.tool
def record_action(case_id: str, action: str, details: dict[str, Any]) -> dict[str, Any]:
    """Record a downstream action taken in response to the decision."""
    record = {
        "event": "action_recorded",
        "case_id": case_id,
        "action": action,
        "details": details,
        "timestamp": datetime.utcnow().isoformat(),
    }
    _append(record)
    return {"recorded": True, "timestamp": record["timestamp"]}


@mcp.tool
def get_case_history(case_id: str) -> list[dict[str, Any]]:
    """Return all log entries for a given case ID."""
    if not LOG_PATH.exists():
        return []
    history: list[dict[str, Any]] = []
    with LOG_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("case_id") == case_id:
                history.append(entry)
    return history


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=9004)
