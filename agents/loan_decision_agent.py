"""Loan Decision Agent.

Uses the DecisionSynthesis MCP server to compute a risk score and a
classification recommendation, then asks Claude to explain the final
decision in a `LoanDecision`.
"""

from __future__ import annotations

import json
import os
from typing import Any

from models.schemas import (
    ApplicantProfile,
    FinancialRiskAnalysis,
    LoanApplication,
    LoanDecision,
)

from ._mcp_runtime import run_mcp_agent


DECISION_URL = os.getenv("DECISION_URL", "http://127.0.0.1:9003/mcp")


SYSTEM_PROMPT = """You are the Loan Decision Agent inside a multi-agent loan-approval system.

You synthesise the prior agents' outputs into a final classification. Use the
DecisionSynthesis MCP tools to:

  - call `compute_risk_score` with:
      credit_score_risk = risk.credit_score_risk_level
      loan_amount_risk  = risk.loan_amount_risk
      dti_risk          = "High" if risk.debt_to_income_ratio > 0.45 else
                          "Medium" if risk.debt_to_income_ratio > 0.30 else "Low"
      employment_risk   = profile.employment_risk
      income_stability_score = profile.income_stability_score
      anomaly_detected = risk.anomaly_detected
      completeness_score = 1.0 if profile.application_completeness_flags is empty,
                           else max(0, 1 - 0.25 * len(flags))
  - call `classify_decision` with that risk_score, anomaly_detected, and
    kyc_verified (kyc_verified is False when profile.application_completeness_flags
    contains "KYC verification" or similar)
  - call `extract_key_factors` to enumerate the top factors

Then return a SINGLE JSON object (no prose, no fences) with EXACTLY these keys:
  {
    "classification": "Approved" | "Rejected" | "Requires Manual Review",
    "risk_score": float 0-100,
    "confidence_level": float 0-1,
    "key_decision_factors": [list of short strings, up to 6],
    "explanation": 3-5 sentence explanation that a customer-service rep
                   could read aloud to the applicant
  }

The classification MUST match what classify_decision returned (do not override
the rules). The explanation must be specific and reference the actual numbers."""


async def run(
    application: LoanApplication,
    profile: ApplicantProfile,
    risk: FinancialRiskAnalysis,
    audit: list[dict[str, Any]] | None = None,
) -> LoanDecision:
    user_prompt = (
        "Make the final loan decision using the prior agents' outputs.\n\n"
        "Application:\n"
        + json.dumps(application.model_dump(mode="json"), indent=2)
        + "\n\nApplicant Profile:\n"
        + json.dumps(profile.model_dump(mode="json"), indent=2)
        + "\n\nFinancial Risk Analysis:\n"
        + json.dumps(risk.model_dump(mode="json"), indent=2)
    )
    payload = await run_mcp_agent(
        mcp_url=DECISION_URL,
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        audit=audit,
        agent_name="LoanDecisionAgent",
    )
    return LoanDecision.model_validate(payload)
