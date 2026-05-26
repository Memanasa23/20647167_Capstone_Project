"""Terminal history viewer.

Examples:
    python -m scripts.history                    # list all cases (table)
    python -m scripts.history --limit 20         # latest 20 cases
    python -m scripts.history --status Approved  # filter by classification
    python -m scripts.history CASE-3163039879    # show one full case
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import requests


API_BASE = os.getenv("LOAN_API_BASE", "http://127.0.0.1:8000")


def _fmt_amount(v) -> str:
    if v is None:
        return "—"
    try:
        return f"₹{float(v):,.0f}"
    except (TypeError, ValueError):
        return str(v)


def _fmt_conf(v) -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v)*100:.0f}%"
    except (TypeError, ValueError):
        return str(v)


def _fmt_risk(v) -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v):.1f}"
    except (TypeError, ValueError):
        return str(v)


def list_cases(limit: int, status_filter: str | None) -> None:
    r = requests.get(f"{API_BASE}/history", params={"limit": limit}, timeout=15)
    r.raise_for_status()
    history = r.json()
    cases = history.get("cases", [])

    if status_filter:
        cases = [c for c in cases if c.get("classification") == status_filter]

    if not cases:
        print("(no cases match)")
        return

    counts = {"Approved": 0, "Rejected": 0, "Requires Manual Review": 0}
    for c in cases:
        cls = c.get("classification")
        if cls in counts:
            counts[cls] += 1

    bar = "─" * 130
    print()
    print(f"  Total cases   : {history.get('count', len(cases))}")
    print(f"  Approved      : {counts['Approved']}")
    print(f"  Manual Review : {counts['Requires Manual Review']}")
    print(f"  Rejected      : {counts['Rejected']}")
    print()
    print(bar)
    print(f"  {'Timestamp':<20}  {'Case ID':<18}  {'Applicant':<10}  "
          f"{'Classification':<25}  {'Risk':<6}  {'Conf':<5}  "
          f"{'Loan Amount':<14}  {'Action':<25}")
    print(bar)
    for c in cases:
        ts = (c.get("timestamp") or "")[:19].replace("T", " ")
        print(
            f"  {ts:<20}  "
            f"{(c.get('case_id') or '—'):<18}  "
            f"{(c.get('applicant_id') or '—'):<10}  "
            f"{(c.get('classification') or '—'):<25}  "
            f"{_fmt_risk(c.get('risk_score')):<6}  "
            f"{_fmt_conf(c.get('confidence_level')):<5}  "
            f"{_fmt_amount(c.get('loan_amount')):<14}  "
            f"{(c.get('action_taken') or '—'):<25}"
        )
    print(bar)
    print()


def show_case(case_id: str) -> None:
    r = requests.get(f"{API_BASE}/history/{case_id}", timeout=15)
    if r.status_code == 404:
        sys.exit(f"case {case_id} not found")
    r.raise_for_status()
    detail = r.json()

    if detail.get("source") != "snapshot":
        print(f"(case {case_id} only has notification-log entries — no full snapshot)")
        for entry in detail.get("entries", []):
            print(json.dumps(entry, indent=2, default=str))
        return

    case = detail["case"]
    app, prof, risk, dec, comp = case["application"], case["profile"], case["risk"], case["decision"], case["compliance"]

    bar = "═" * 78
    def banner(label: str) -> None:
        print(f"\n╔{bar}╗\n║ {label:<76} ║\n╚{bar}╝")

    banner(f"CASE {comp['case_id']}  |  {dec['classification']}")
    print(f"  Applicant       : {app['applicant_id']} (age {app['age']}, {app['employment_type']})")
    print(f"  Loan            : ₹{app['loan_amount']:,.0f} over {app['loan_tenure_months']} months")
    print(f"  Income          : ₹{app['income']:,.0f} / year")
    print(f"  Credit Score    : {app['credit_score']}")
    print(f"  Risk Score      : {dec['risk_score']:.2f} / 100")
    print(f"  Confidence      : {int(dec['confidence_level']*100)}%")
    print(f"  Action Taken    : {comp['action_taken']}")
    print(f"  Case Timestamp  : {comp['timestamp']}")

    banner("PROFILE")
    print(f"  income_stability_score      : {prof['income_stability_score']}")
    print(f"  employment_risk             : {prof['employment_risk']}")
    print(f"  credit_history_summary      : {prof['credit_history_summary']}")
    print(f"  application_completeness    : {prof['application_completeness_flags'] or '✓ complete'}")
    if prof.get("notes"):
        print(f"  notes                       : {prof['notes']}")

    banner("RISK")
    print(f"  debt_to_income_ratio        : {risk['debt_to_income_ratio']}")
    print(f"  credit_score_risk_level     : {risk['credit_score_risk_level']}")
    print(f"  loan_amount_risk            : {risk['loan_amount_risk']}")
    print(f"  anomaly_detected            : {risk['anomaly_detected']}")
    print(f"  reasoning                   : {risk['reasoning']}")

    banner("DECISION FACTORS & EXPLANATION")
    for f in dec["key_decision_factors"]:
        print(f"   • {f}")
    print(f"\n  {dec['explanation']}")

    banner(f"AUDIT TRAIL — {len(case.get('audit_trail', []))} entries")
    for i, e in enumerate(case.get("audit_trail", []), 1):
        if "tool" in e:
            preview = (e.get("result_preview") or "").replace("\n", " ")
            if len(preview) > 60:
                preview = preview[:57] + "..."
            print(f"  {i:>2}. [{e['agent']:24s}] tool={e['tool']:30s} → {preview}")
        else:
            extras = ", ".join(
                f"{k}={v}" for k, v in e.items()
                if k not in {"agent", "status", "timestamp"}
            )
            marker = "✓" if e.get("status") == "completed" else "▶"
            print(f"  {i:>2}. [{e['agent']:24s}] {marker} {e.get('status', ''):10s} {extras}")
    print()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case_id", nargs="?", help="If provided, drill into this case_id.")
    ap.add_argument("--limit", type=int, default=200, help="Max cases when listing (default 200).")
    ap.add_argument("--status", choices=["Approved", "Rejected", "Requires Manual Review"],
                    help="Filter the list by classification.")
    args = ap.parse_args()

    if args.case_id:
        show_case(args.case_id)
    else:
        list_cases(limit=args.limit, status_filter=args.status)


if __name__ == "__main__":
    main()
