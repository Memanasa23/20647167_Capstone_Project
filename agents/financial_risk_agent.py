"""Financial Risk Analysis Agent.

Uses the RiskRulesDB MCP server to compute DTI, credit/loan-amount risk
bands, regulatory checks and heuristic anomalies, then asks Claude to
summarise the result as a `FinancialRiskAnalysis`.
"""

from __future__ import annotations

import json
import os
from typing import Any

from models.schemas import ApplicantProfile, FinancialRiskAnalysis, LoanApplication

from ._mcp_runtime import run_mcp_agent


RISK_RULES_URL = os.getenv("RISK_RULES_URL", "http://127.0.0.1:9002/mcp")


SYSTEM_PROMPT = """You are the Financial Risk Analysis Agent inside a multi-agent loan-approval system.

Use the RiskRulesDB MCP tools to:
  - resolve the credit-score risk band (`get_credit_score_band`)
  - resolve the loan-amount risk band (`get_loan_amount_band`)
  - compute DTI (`evaluate_dti`) — first compute the new EMI for the loan
    using a simple flat formula: new_emi = loan_amount / loan_tenure_months
  - detect anomalies (`detect_anomalies`) by passing the full application
  - fetch regulatory rules when needed (`get_regulatory_rules`)

Then return a SINGLE JSON object (no prose, no fences) with EXACTLY these keys:
  {
    "debt_to_income_ratio": float,
    "credit_score_risk_level": "Low" | "Medium" | "High",
    "loan_amount_risk": "Low" | "Medium" | "High",
    "anomaly_detected": bool,
    "anomaly_details": short string listing the anomaly flags (or ""),
    "reasoning": 2-4 sentence explanation citing the tool outputs
  }

Base every conclusion on the actual tool results. The reasoning must
reference the credit band, DTI value, and any anomaly flags."""


async def run(
    application: LoanApplication,
    profile: ApplicantProfile,
    audit: list[dict[str, Any]] | None = None,
) -> FinancialRiskAnalysis:
    user_prompt = (
        "Analyse the financial risk of this loan application.\n\n"
        "Application:\n"
        + json.dumps(application.model_dump(mode="json"), indent=2)
        + "\n\nApplicant Profile (from prior agent):\n"
        + json.dumps(profile.model_dump(mode="json"), indent=2)
    )
    payload = await run_mcp_agent(
        mcp_url=RISK_RULES_URL,
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        audit=audit,
        agent_name="FinancialRiskAgent",
    )
    return FinancialRiskAnalysis.model_validate(payload)
