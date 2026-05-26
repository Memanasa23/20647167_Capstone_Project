"""ApplicantDB MCP Server.

Provides tools that the Applicant Profile Agent uses to retrieve
KYC, employment, banking and historical data about an applicant.

Run:
    python -m mcp_servers.applicant_db
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastmcp import FastMCP


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "applicants.json"


def _load_applicants() -> dict[str, Any]:
    with DATA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


mcp = FastMCP("ApplicantDB")


@mcp.tool
def get_applicant_record(applicant_id: str) -> dict[str, Any]:
    """Return the full KYC + employment + banking record for an applicant.

    Args:
        applicant_id: The applicant's unique identifier (e.g. "A1001").
    Returns:
        Dict with KYC verification, employment history, salary credits, banking
        relationship, prior defaults and missing documents. Returns
        {"found": False} when the applicant is unknown.
    """
    db = _load_applicants()
    record = db.get(applicant_id)
    if record is None:
        return {"found": False, "applicant_id": applicant_id}
    return {"found": True, **record}


@mcp.tool
def list_known_applicants() -> list[str]:
    """Return the list of applicant IDs known to ApplicantDB."""
    return list(_load_applicants().keys())


@mcp.tool
def check_document_completeness(applicant_id: str) -> dict[str, Any]:
    """Check whether the applicant has any missing required documents.

    Returns a structure with `complete` (bool) and a `missing` list.
    """
    db = _load_applicants()
    record = db.get(applicant_id)
    if record is None:
        return {"complete": False, "missing": ["entire_record"], "reason": "applicant_not_found"}
    missing = list(record.get("missing_documents", []))
    if not record.get("kyc_verified", False):
        missing.append("KYC verification")
    return {"complete": len(missing) == 0, "missing": missing}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=9001)
