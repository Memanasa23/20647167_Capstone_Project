"""End-to-end smoke test for the agentic loan pipeline.

Boots nothing on its own — assumes the 4 MCP servers are already running
(use scripts/start_all.sh or `python -m mcp_servers.<name>` per server).
Runs the LangGraph orchestrator directly and prints the result.

    python -m scripts.smoke_test            # uses applicant A1001
    python -m scripts.smoke_test A1005      # specific applicant
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone

from models.schemas import LoanApplication
from orchestrator.graph import evaluate_application


SAMPLES = {
    "A1001": dict(applicant_id="A1001", age=34, income=1140000, employment_type="Salaried",
                  credit_score=765, loan_amount=1200000, loan_tenure_months=60,
                  existing_liabilities=12000, location="Bengaluru"),
    "A1002": dict(applicant_id="A1002", age=24, income=456000, employment_type="Contract",
                  credit_score=610, loan_amount=900000, loan_tenure_months=72,
                  existing_liabilities=18000, location="Pune"),
    "A1003": dict(applicant_id="A1003", age=29, income=744000, employment_type="Self-Employed",
                  credit_score=695, loan_amount=600000, loan_tenure_months=48,
                  existing_liabilities=8000, location="Hyderabad"),
    "A1004": dict(applicant_id="A1004", age=41, income=2160000, employment_type="Salaried",
                  credit_score=820, loan_amount=4500000, loan_tenure_months=120,
                  existing_liabilities=22000, location="Mumbai"),
    "A1005": dict(applicant_id="A1005", age=19, income=0, employment_type="Unemployed",
                  credit_score=520, loan_amount=2000000, loan_tenure_months=84,
                  existing_liabilities=0, location="Chennai"),
}


async def main(applicant_id: str) -> None:
    sample = SAMPLES.get(applicant_id)
    if sample is None:
        raise SystemExit(f"unknown applicant {applicant_id}; choose one of {list(SAMPLES)}")
    sample["application_timestamp"] = datetime.now(timezone.utc).isoformat()
    application = LoanApplication.model_validate(sample)

    print(f"\n▶ Running pipeline for {applicant_id} ...\n")
    result = await evaluate_application(application)

    print("=" * 70)
    print(f"Decision        : {result.decision.classification}")
    print(f"Risk Score      : {result.decision.risk_score:.1f}/100")
    print(f"Confidence      : {result.decision.confidence_level*100:.0f}%")
    print(f"Case ID         : {result.compliance.case_id}")
    print(f"Action Taken    : {result.compliance.action_taken}")
    print("=" * 70)
    print("\nKey Decision Factors:")
    for f in result.decision.key_decision_factors:
        print(f"  - {f}")
    print(f"\nExplanation:\n  {result.decision.explanation}")
    print(f"\nAudit trail entries: {len(result.audit_trail)}")
    print("\nFull JSON:")
    print(json.dumps(result.model_dump(mode="json"), indent=2, default=str))


if __name__ == "__main__":
    aid = sys.argv[1] if len(sys.argv) > 1 else "A1001"
    asyncio.run(main(aid))
