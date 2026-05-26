"""FastAPI microservice exposing the loan-evaluation pipeline.

Endpoints:
  GET  /health                  — liveness probe
  GET  /applicants              — list known applicants (helper for the UI)
  POST /apply                   — submit a loan application, run the full
                                  multi-agent pipeline and return the result
  GET  /history                 — summary list of every past decision
  GET  /history/{case_id}       — full evaluation snapshot for one case

Run:
    uvicorn microservice.api:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from models.schemas import LoanApplication, LoanEvaluationResult
from orchestrator.graph import evaluate_application


ROOT = Path(__file__).resolve().parent.parent
CASES_DIR = ROOT / "logs" / "cases"
CASES_DIR.mkdir(parents=True, exist_ok=True)
NOTIFICATIONS_LOG = ROOT / "logs" / "notifications.log"


app = FastAPI(
    title="Agentic Loan Approval API",
    version="1.1",
    description="Microservice front door for the multi-agent loan evaluation system.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/applicants")
async def list_applicants() -> dict[str, list[dict[str, str]]]:
    """List the seeded applicant IDs (helper for the chatbot UI)."""
    data_path = ROOT / "data" / "applicants.json"
    with data_path.open("r", encoding="utf-8") as fh:
        records = json.load(fh)
    summary = [
        {"applicant_id": rid, "full_name": rec.get("full_name", "")}
        for rid, rec in records.items()
    ]
    return {"applicants": summary}


def _persist_case(result: LoanEvaluationResult) -> None:
    """Write the full evaluation snapshot under logs/cases/<case_id>.json."""
    case_id = result.compliance.case_id
    out_path = CASES_DIR / f"{case_id}.json"
    payload = result.model_dump(mode="json")
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)


@app.post("/apply", response_model=LoanEvaluationResult)
async def apply(application: LoanApplication) -> LoanEvaluationResult:
    """Run the full multi-agent loan evaluation pipeline and persist the result."""
    try:
        result = await evaluate_application(application)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Pipeline failure: {exc}") from exc

    try:
        _persist_case(result)
    except Exception as exc:  # noqa: BLE001
        # Persistence failure shouldn't block the response.
        print(f"[warn] failed to persist case {result.compliance.case_id}: {exc}")

    return result


def _load_notifications_index() -> dict[str, dict[str, Any]]:
    """Aggregate notifications.log into a {case_id: summary} index.

    Used as a fallback when a case_id appears in the notifications log
    but no full snapshot exists under logs/cases/.
    """
    index: dict[str, dict[str, Any]] = {}
    if not NOTIFICATIONS_LOG.exists():
        return index
    with NOTIFICATIONS_LOG.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            cid = entry.get("case_id")
            if not cid:
                continue
            slot = index.setdefault(
                cid,
                {
                    "case_id": cid,
                    "applicant_id": None,
                    "classification": None,
                    "action_taken": None,
                    "loan_amount": None,
                    "risk_score": None,
                    "confidence_level": None,
                    "timestamp": None,
                },
            )
            if entry.get("event") == "case_opened":
                slot["timestamp"] = entry.get("timestamp")
                slot["classification"] = entry.get("classification")
                slot["applicant_id"] = entry.get("applicant_id")
            elif entry.get("event") == "action_recorded":
                slot["action_taken"] = entry.get("action")
                details = entry.get("details") or {}
                slot["loan_amount"] = details.get("loan_amount")
                slot["risk_score"] = details.get("risk_score")
                slot["confidence_level"] = details.get("confidence_level")
                if not slot.get("applicant_id"):
                    slot["applicant_id"] = details.get("applicant_id")
    return index


def _summary_from_case_file(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return {
        "case_id": data["compliance"]["case_id"],
        "applicant_id": data["application"]["applicant_id"],
        "classification": data["decision"]["classification"],
        "action_taken": data["compliance"]["action_taken"],
        "loan_amount": data["application"]["loan_amount"],
        "risk_score": data["decision"]["risk_score"],
        "confidence_level": data["decision"]["confidence_level"],
        "timestamp": data["compliance"]["timestamp"],
        "has_full_snapshot": True,
    }


@app.get("/history")
async def get_history(limit: int = 100) -> dict[str, Any]:
    """Return a summary of every past decision, newest first.

    Merges two sources:
      - logs/cases/<id>.json  (full evaluation snapshots, primary source)
      - logs/notifications.log (fallback for cases without a snapshot)
    """
    summaries: dict[str, dict[str, Any]] = {}

    for case_file in CASES_DIR.glob("CASE-*.json"):
        try:
            summary = _summary_from_case_file(case_file)
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] could not parse {case_file}: {exc}")
            continue
        summaries[summary["case_id"]] = summary

    # Backfill any case_ids that only exist in notifications.log.
    notif_index = _load_notifications_index()
    for cid, slot in notif_index.items():
        if cid not in summaries:
            slot = dict(slot)
            slot["has_full_snapshot"] = False
            summaries[cid] = slot

    items = sorted(
        summaries.values(),
        key=lambda s: s.get("timestamp") or "",
        reverse=True,
    )
    return {"count": len(items), "cases": items[:limit]}


@app.get("/history/{case_id}")
async def get_case(case_id: str) -> dict[str, Any]:
    """Return the full saved evaluation for a given case_id.

    If no snapshot file exists (e.g. case predates persistence), return
    the aggregated notification-log entries for that case_id instead.
    """
    snapshot = CASES_DIR / f"{case_id}.json"
    if snapshot.exists():
        with snapshot.open("r", encoding="utf-8") as fh:
            return {"source": "snapshot", "case": json.load(fh)}

    # Fallback: pull from notifications.log
    if NOTIFICATIONS_LOG.exists():
        entries = []
        with NOTIFICATIONS_LOG.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if e.get("case_id") == case_id:
                    entries.append(e)
        if entries:
            return {"source": "notifications_log", "entries": entries}

    raise HTTPException(status_code=404, detail=f"case {case_id} not found")
