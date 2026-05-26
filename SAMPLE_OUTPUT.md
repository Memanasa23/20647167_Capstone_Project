# Sample Run — Agentic Loan Approval System

End-to-end output of a single `POST /apply` request, captured by
[scripts/demo.py](scripts/demo.py). The same payload is reproducible at any time with:

```bash
./scripts/start_all.sh
python -m scripts.demo approved     # or: review  | rejected
```

The result is also persisted as JSON under `logs/demo_<scenario>_<case-id>.json`.

---

## Scenario A — Approved (strong applicant)

### Request

```json
POST http://127.0.0.1:8000/apply
{
  "applicant_id":"A1001","age":34,"income":1140000,
  "employment_type":"Salaried","credit_score":765,
  "loan_amount":1200000,"loan_tenure_months":60,
  "existing_liabilities":12000,"location":"Bengaluru"
}
```

### Agent-by-agent output

```text
║ STEP 0 — INPUT: Loan Application                                             ║
╚══════════════════════════════════════════════════════════════════════════════╝
  Applicant ID         : A1001
  Age / Employment     : 34 / Salaried
  Annual Income        : ₹   1,140,000
  Credit Score         : 765
  Loan Amount × Tenure : ₹1,200,000 × 60 months
  Existing Liabilities : ₹12,000 / month
  Location             : Bengaluru
  Submitted At         : 2026-05-22T09:09:47.374891Z

╔══════════════════════════════════════════════════════════════════════════════╗
║ STEP 1 — Applicant Profile Agent  (MCP: ApplicantDB)                         ║
╚══════════════════════════════════════════════════════════════════════════════╝
  Income Stability Score      : 0.93
  Employment Risk             : Low
  Credit History Summary      : Strong credit profile: credit score 765, 8 years of credit history, 0 prior defaults, and 2 previously closed loans in good standing.
  Application Completeness    : ✓ complete
  Notes                       :
     Aarav Mehta is a highly stable applicant. KYC is verified, salary
     credits are consistent across all 12 of the last 12 months, employment
     tenure is 7 years, and the bank relationship spans 60 months. Existing
     liabilities of ₹12,000/month are modest relative to a monthly income
     of ₹95,000 (~12.6% obligation ratio). No concerns identified.

╔══════════════════════════════════════════════════════════════════════════════╗
║ STEP 2 — Financial Risk Analysis Agent  (MCP: RiskRulesDB)                   ║
╚══════════════════════════════════════════════════════════════════════════════╝
  Debt-to-Income Ratio        : 0.3368
  Credit Score Risk Level     : Low
  Loan Amount Risk            : Medium
  Anomaly Detected            : False
  Anomaly Details             : —
  Reasoning                   :
     The applicant's credit score of 765 falls in the 750–900 band, rated
     'Low' risk, reflecting an excellent credit history with zero defaults
     and two cleanly closed loans. The requested loan amount of ₹12,00,000
     sits in the ₹5,00,001–₹25,00,000 band, classified as 'Medium' risk —
     elevated but well within a manageable range given the applicant's
     income stability score of 0.93 and 7-year salaried tenure. The DTI
     ratio of 33.68% (existing liabilities of ₹12,000 plus new EMI of
     ₹20,000 against monthly income of ₹95,000) is rated 'Medium',
     indicating that total debt obligations consume roughly one-third of
     income — acceptable but worth monitoring. No anomaly flags were raised
     by the heuristic engine, corroborating the prior agent's assessment
     that this is a clean, low-concern application overall.

╔══════════════════════════════════════════════════════════════════════════════╗
║ STEP 3 — Loan Decision Agent  (MCP: DecisionSynthesis)                       ║
╚══════════════════════════════════════════════════════════════════════════════╝
  Classification              : Approved
  Risk Score                  : 30.84 / 100
  Confidence Level            : 88%
  Key Decision Factors        :
     • Low credit score risk — excellent score of 765 with zero prior defaults
     • Strong credit history — 8 years, 2 cleanly closed loans
     • Low employment risk — salaried with 7-year tenure
     • High income stability score of 0.93 across 12 consistent salary credits
     • Medium DTI of 33.68% — manageable but monitored
     • No anomalies detected and application fully complete with KYC verified
  Explanation                 :
     Congratulations — your loan application for ₹12,00,000 has been
     approved. Your credit score of 765, zero defaults, and 8-year credit
     history place you in the lowest credit risk band, and your income
     stability score of 0.93 reflects 12 consecutive months of consistent
     salary credits. Your debt-to-income ratio of 33.68% — combining your
     existing ₹12,000 monthly liability with the projected new EMI — is
     rated Medium and sits comfortably within acceptable thresholds. No
     anomalies were flagged by our risk engine, your KYC is fully verified,
     and your application was complete with no missing information. These
     strong fundamentals resulted in a low overall risk score of 30.84 out
     of 100, giving us high confidence in approving your request.

╔══════════════════════════════════════════════════════════════════════════════╗
║ STEP 4 — Compliance & Action Agent  (MCP: NotificationSystem)                ║
╚══════════════════════════════════════════════════════════════════════════════╝
  Action Taken                : Disburse Loan
  Notification Sent           : True
  Case ID                     : CASE-6FD5D5C7A6
  Timestamp                   : 2026-05-22T09:10:34.853364
  Summary                     :
     Applicant Aarav Mehta (A1001) was approved for a ₹12,00,000 loan over
     60 months, achieving a low risk score of 30.84/100 with 88% model
     confidence, underpinned by a credit score of 765, zero defaults, high
     income stability (0.93), and no anomalies detected. An approval
     notification was dispatched via email and SMS, and the loan
     disbursement action has been recorded in the audit trail. The case is
     fully logged under CASE-6FD5D5C7A6 for downstream processing.

╔══════════════════════════════════════════════════════════════════════════════╗
║ AUDIT TRAIL — Per-tool-call (proves agents really used the MCP servers)      ║
╚══════════════════════════════════════════════════════════════════════════════╝
   1. [ApplicantProfileAgent   ] ▶ started    
   2. [ApplicantProfileAgent   ] tool=get_applicant_record           → {"found": true, "applicant_id": "A1001", "full_name": "Aa...
   3. [ApplicantProfileAgent   ] tool=check_document_completeness    → {"complete": true, "missing": []}
   4. [ApplicantProfileAgent   ] ✓ completed  employment_risk=Low
   5. [FinancialRiskAgent      ] ▶ started    
   6. [FinancialRiskAgent      ] tool=get_credit_score_band          → {"min": 750, "max": 900, "risk_level": "Low", "descriptio...
   7. [FinancialRiskAgent      ] tool=get_loan_amount_band           → {"min": 500001, "max": 2500000, "risk_level": "Medium"}
   8. [FinancialRiskAgent      ] tool=evaluate_dti                   → {"dti": 0.3368, "risk_level": "Medium"}
   9. [FinancialRiskAgent      ] tool=detect_anomalies               → {"anomaly_detected": false, "flags": []}
  10. [FinancialRiskAgent      ] ✓ completed  dti=0.3368, anomaly=False
  11. [LoanDecisionAgent       ] ▶ started    
  12. [LoanDecisionAgent       ] tool=compute_risk_score             → {"risk_score": 30.84}
  13. [LoanDecisionAgent       ] tool=extract_key_factors            → {"key_decision_factors": ["All key risk indicators within...
  14. [LoanDecisionAgent       ] tool=classify_decision              → {"classification": "Approved", "confidence_level": 0.88, ...
  15. [LoanDecisionAgent       ] ✓ completed  classification=Approved, risk_score=30.84
  16. [ComplianceAgent         ] ▶ started    
  17. [ComplianceAgent         ] tool=open_case                      → {"case_id": "CASE-6FD5D5C7A6", "timestamp": "2026-05-22T0...
  18. [ComplianceAgent         ] tool=send_notification              → {"notification_sent": true, "channel": "email+sms", "time...
  19. [ComplianceAgent         ] tool=record_action                  → {"recorded": true, "timestamp": "2026-05-22T09:10:42.4953...
  20. [ComplianceAgent         ] ✓ completed  case_id=CASE-6FD5D5C7A6

╔══════════════════════════════════════════════════════════════════════════════╗
║ END — scenario: approved  |  classification: Approved  |  case: CASE-6FD5D5C7A6 ║
```

### Final decision summary

| Field           | Value                                  |
|-----------------|----------------------------------------|
| Classification  | **Approved**                           |
| Risk Score      | 30.84 / 100                            |
| Confidence      | 88%                                    |
| Case ID         | CASE-6FD5D5C7A6                        |
| Action Taken    | Disburse Loan                          |
| Notification    | Sent via email + SMS                   |
| Audit entries   | 20 (per-tool-call MCP trace)           |

---

## What this proves

1. **Multi-agent orchestration is live** — LangGraph runs `applicant_profile → financial_risk → loan_decision → compliance` and threads state between them.
2. **MCP tool-use is real, not mocked** — every numbered audit row from `get_applicant_record` through `record_action` is a genuine FastMCP `tools/call` over HTTP transport against four independent MCP servers (ports 9001–9004).
3. **The LLM is reasoning, not templating** — Claude Sonnet 4.6 picks which MCP tools to invoke, decides on `compute_risk_score` arguments from prior agents' outputs, and writes the explanation grounded in the actual numbers returned by the tools.
4. **Decisions are explainable and auditable** — every run produces a numeric risk score, a confidence level, a ranked list of key factors, a customer-facing explanation, and a persistent log entry in `logs/notifications.log`.
5. **Architecture is loosely coupled** — six independent processes (4 MCP servers + microservice + UI). Each MCP server can be edited and restarted in isolation; the orchestrator and agents do not need to know about implementation details.

## Other scenarios bundled

| Command                              | Outcome                  | Action                     |
|--------------------------------------|--------------------------|----------------------------|
| `python -m scripts.demo approved`    | Approved (low risk)      | Disburse Loan              |
| `python -m scripts.demo review`      | Requires Manual Review   | Route to Underwriter       |
| `python -m scripts.demo rejected`    | Rejected (high DTI)      | Send Rejection Letter      |
