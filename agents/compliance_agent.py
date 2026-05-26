"""Compliance & Action Orchestrator Agent.

Uses the NotificationSystem MCP server to open an audit case, dispatch a
notification to the applicant and record the downstream action, then
returns a `ComplianceAction` summarising what happened.
"""

from __future__ import annotations

import json
import os
from typing import Any

from models.schemas import (
    ApplicantProfile,
    ComplianceAction,
    FinancialRiskAnalysis,
    LoanApplication,
    LoanDecision,
)

from ._mcp_runtime import run_mcp_agent


NOTIFICATION_URL = os.getenv("NOTIFICATION_URL", "http://127.0.0.1:9004/mcp")


SYSTEM_PROMPT = """You are the Compliance & Action Orchestrator Agent inside a multi-agent loan-approval system.

You are the final agent in the chain. You must use the NotificationSystem
MCP tools to record an auditable trail of what happens after the decision:

  1. Call `open_case` with the applicant_id and the classification.
  2. Compose a short, polite notification message tailored to the
     classification (Approved / Rejected / Requires Manual Review) and call
     `send_notification`.
  3. Call `record_action` with one of:
        - "Disburse Loan"           when classification == "Approved"
        - "Send Rejection Letter"   when classification == "Rejected"
        - "Route to Underwriter"    when classification == "Requires Manual Review"
     pass relevant details (loan_amount, risk_score, top factors).

Then return a SINGLE JSON object (no prose, no fences) with EXACTLY these keys:
  {
    "action_taken": one of the three action strings above,
    "notification_sent": bool (true if send_notification reported success),
    "case_id": the case_id returned by open_case,
    "timestamp": the timestamp returned by open_case (ISO-8601 string),
    "summary": 1-3 sentence summary of the case and the action taken
  }"""


async def run(
    application: LoanApplication,
    profile: ApplicantProfile,
    risk: FinancialRiskAnalysis,
    decision: LoanDecision,
    audit: list[dict[str, Any]] | None = None,
) -> ComplianceAction:
    user_prompt = (
        "Carry out the compliance & notification actions for this decision.\n\n"
        "Application:\n"
        + json.dumps(application.model_dump(mode="json"), indent=2)
        + "\n\nApplicant Profile:\n"
        + json.dumps(profile.model_dump(mode="json"), indent=2)
        + "\n\nFinancial Risk Analysis:\n"
        + json.dumps(risk.model_dump(mode="json"), indent=2)
        + "\n\nLoan Decision:\n"
        + json.dumps(decision.model_dump(mode="json"), indent=2)
    )
    payload = await run_mcp_agent(
        mcp_url=NOTIFICATION_URL,
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        audit=audit,
        agent_name="ComplianceAgent",
    )
    return ComplianceAction.model_validate(payload)
