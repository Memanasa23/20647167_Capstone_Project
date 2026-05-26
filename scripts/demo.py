"""Live demo runner — submits a sample application to the FastAPI
microservice and prints a clean, agent-by-agent breakdown of the result.

Use during the evaluation walkthrough:

    python -m scripts.demo                  # default: approved case (A1001)
    python -m scripts.demo approved         # strong applicant -> Approved
    python -m scripts.demo review           # marginal applicant -> Manual Review
    python -m scripts.demo rejected         # weak applicant -> Rejected

The script hits POST http://127.0.0.1:8000/apply, so start the stack
first with ./scripts/start_all.sh.
"""

from __future__ import annotations

import json
import os
import sys
import textwrap
from datetime import datetime, timezone

import requests


API_BASE = os.getenv("LOAN_API_BASE", "http://127.0.0.1:8000")


SCENARIOS: dict[str, dict] = {
    "approved": {
        "applicant_id": "A1001", "age": 34, "income": 1140000,
        "employment_type": "Salaried", "credit_score": 765,
        "loan_amount": 1200000, "loan_tenure_months": 60,
        "existing_liabilities": 12000, "location": "Bengaluru",
    },
    "review": {
        "applicant_id": "A1003", "age": 29, "income": 744000,
        "employment_type": "Self-Employed", "credit_score": 695,
        "loan_amount": 600000, "loan_tenure_months": 48,
        "existing_liabilities": 8000, "location": "Hyderabad",
    },
    "rejected": {
        "applicant_id": "A1002", "age": 24, "income": 456000,
        "employment_type": "Contract", "credit_score": 610,
        "loan_amount": 900000, "loan_tenure_months": 72,
        "existing_liabilities": 18000, "location": "Pune",
    },
}


def banner(label: str) -> None:
    bar = "═" * 78
    print(f"\n╔{bar}╗")
    print(f"║ {label:<76} ║")
    print(f"╚{bar}╝")


def wrap(text: str, indent: str = "     ") -> None:
    for line in textwrap.wrap(text, 70):
        print(f"{indent}{line}")


def print_input(app: dict) -> None:
    banner("STEP 0 — INPUT: Loan Application")
    print(f"  Applicant ID         : {app['applicant_id']}")
    print(f"  Age / Employment     : {app['age']} / {app['employment_type']}")
    print(f"  Annual Income        : ₹{app['income']:>12,.0f}")
    print(f"  Credit Score         : {app['credit_score']}")
    print(f"  Loan Amount × Tenure : ₹{app['loan_amount']:,.0f} × {app['loan_tenure_months']} months")
    print(f"  Existing Liabilities : ₹{app['existing_liabilities']:,.0f} / month")
    print(f"  Location             : {app['location']}")
    print(f"  Submitted At         : {app['application_timestamp']}")


def print_profile(prof: dict) -> None:
    banner("STEP 1 — Applicant Profile Agent  (MCP: ApplicantDB)")
    print(f"  Income Stability Score      : {prof['income_stability_score']}")
    print(f"  Employment Risk             : {prof['employment_risk']}")
    print(f"  Credit History Summary      : {prof['credit_history_summary']}")
    flags = prof['application_completeness_flags']
    print(f"  Application Completeness    : {flags if flags else '✓ complete'}")
    if prof.get('notes'):
        print(f"  Notes                       :")
        wrap(prof['notes'])


def print_risk(risk: dict) -> None:
    banner("STEP 2 — Financial Risk Analysis Agent  (MCP: RiskRulesDB)")
    print(f"  Debt-to-Income Ratio        : {risk['debt_to_income_ratio']}")
    print(f"  Credit Score Risk Level     : {risk['credit_score_risk_level']}")
    print(f"  Loan Amount Risk            : {risk['loan_amount_risk']}")
    print(f"  Anomaly Detected            : {risk['anomaly_detected']}")
    print(f"  Anomaly Details             : {risk['anomaly_details'] or '—'}")
    print(f"  Reasoning                   :")
    wrap(risk['reasoning'])


def print_decision(dec: dict) -> None:
    banner("STEP 3 — Loan Decision Agent  (MCP: DecisionSynthesis)")
    print(f"  Classification              : {dec['classification']}")
    print(f"  Risk Score                  : {dec['risk_score']} / 100")
    print(f"  Confidence Level            : {int(dec['confidence_level'] * 100)}%")
    print(f"  Key Decision Factors        :")
    for f in dec['key_decision_factors']:
        print(f"     • {f}")
    print(f"  Explanation                 :")
    wrap(dec['explanation'])


def print_compliance(comp: dict) -> None:
    banner("STEP 4 — Compliance & Action Agent  (MCP: NotificationSystem)")
    print(f"  Action Taken                : {comp['action_taken']}")
    print(f"  Notification Sent           : {comp['notification_sent']}")
    print(f"  Case ID                     : {comp['case_id']}")
    print(f"  Timestamp                   : {comp['timestamp']}")
    print(f"  Summary                     :")
    wrap(comp['summary'])


def print_audit_trail(trail: list) -> None:
    banner("AUDIT TRAIL — Per-tool-call (proves agents really used the MCP servers)")
    for i, e in enumerate(trail, 1):
        if "tool" in e:
            preview = e["result_preview"].replace("\n", " ")
            if len(preview) > 60:
                preview = preview[:57] + "..."
            print(f"  {i:>2}. [{e['agent']:24s}] tool={e['tool']:30s} → {preview}")
        else:
            extras = ", ".join(
                f"{k}={v}" for k, v in e.items()
                if k not in {"agent", "status", "timestamp"}
            )
            marker = "✓" if e["status"] == "completed" else "▶"
            print(f"  {i:>2}. [{e['agent']:24s}] {marker} {e['status']:10s} {extras}")


def main() -> None:
    scenario = sys.argv[1] if len(sys.argv) > 1 else "approved"
    if scenario not in SCENARIOS:
        sys.exit(f"unknown scenario {scenario!r}; choose one of {list(SCENARIOS)}")

    payload = dict(SCENARIOS[scenario])
    payload["application_timestamp"] = datetime.now(timezone.utc).isoformat()

    print(f"\n▶ Submitting '{scenario}' scenario to {API_BASE}/apply ...")
    print("  (Profile → Risk → Decision → Compliance — running, please wait ~30–60s)\n")

    resp = requests.post(f"{API_BASE}/apply", json=payload, timeout=300)
    resp.raise_for_status()
    r = resp.json()

    print_input(r["application"])
    print_profile(r["profile"])
    print_risk(r["risk"])
    print_decision(r["decision"])
    print_compliance(r["compliance"])
    print_audit_trail(r["audit_trail"])

    banner(f"END — scenario: {scenario}  |  classification: {r['decision']['classification']}"
           f"  |  case: {r['compliance']['case_id']}")

    out_path = f"logs/demo_{scenario}_{r['compliance']['case_id']}.json"
    with open(out_path, "w") as fh:
        json.dump(r, fh, indent=2, default=str)
    print(f"\nFull JSON snapshot saved to: {out_path}\n")


if __name__ == "__main__":
    main()
