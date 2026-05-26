"""Applicant Profile Agent.

Pulls KYC + employment + banking data from the ApplicantDB MCP server
and synthesises an `ApplicantProfile` using Claude Sonnet 4.6.
"""

from __future__ import annotations

import json
import os
from typing import Any

from models.schemas import ApplicantProfile, LoanApplication

from ._mcp_runtime import run_mcp_agent


APPLICANT_DB_URL = os.getenv("APPLICANT_DB_URL", "http://127.0.0.1:9001/mcp")


SYSTEM_PROMPT = """You are the Applicant Profile Agent inside a multi-agent loan-approval system.

Your job is to build a structured profile of the applicant by calling tools on
the ApplicantDB MCP server. Always:
  - call `get_applicant_record` for the applicant_id
  - call `check_document_completeness` for the same applicant_id
  - call any other tool you find useful

Then return a SINGLE JSON object (no prose, no markdown fences) with EXACTLY these keys:
  {
    "income_stability_score": float between 0 and 1,
    "employment_risk": "Low" | "Medium" | "High",
    "credit_history_summary": short string,
    "application_completeness_flags": [list of short strings describing gaps],
    "notes": short string with any concerns or context
  }

Scoring guidance:
  - income_stability_score reflects salary regularity, employment tenure, and
    bank-relationship length. Regular salary for 5+ years -> >= 0.85.
  - employment_risk is High when years_of_employment < 1 or salary_consistency
    is None/Irregular. Low when tenure >= 3 years and regular credits.
  - application_completeness_flags must include any missing documents and
    KYC failures. Empty list if everything is complete.

Do not invent data. Base every field on the tool responses."""


async def run(application: LoanApplication, audit: list[dict[str, Any]] | None = None) -> ApplicantProfile:
    user_prompt = (
        "Build the profile for the following loan application:\n\n"
        + json.dumps(application.model_dump(mode="json"), indent=2)
    )
    payload = await run_mcp_agent(
        mcp_url=APPLICANT_DB_URL,
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        audit=audit,
        agent_name="ApplicantProfileAgent",
    )
    return ApplicantProfile.model_validate(payload)
