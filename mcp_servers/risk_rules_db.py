"""RiskRulesDB MCP Server.

Provides tools that the Financial Risk Analysis Agent uses to evaluate
credit-score bands, DTI thresholds, loan amount risk, regulatory rules
and anomaly heuristics.

Run:
    python -m mcp_servers.risk_rules_db
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastmcp import FastMCP


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "risk_rules.json"


def _load_rules() -> dict[str, Any]:
    with DATA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


mcp = FastMCP("RiskRulesDB")


@mcp.tool
def get_credit_score_band(credit_score: int) -> dict[str, Any]:
    """Return the credit-risk band the given score falls into."""
    rules = _load_rules()
    for band in rules["credit_score_bands"]:
        if band["min"] <= credit_score <= band["max"]:
            return band
    return {"risk_level": "High", "description": "Out of band"}


@mcp.tool
def get_loan_amount_band(loan_amount: float) -> dict[str, Any]:
    """Return the loan-amount risk band for a given loan amount."""
    rules = _load_rules()
    for band in rules["loan_amount_bands"]:
        if band["min"] <= loan_amount <= band["max"]:
            return band
    return {"risk_level": "High"}


@mcp.tool
def get_dti_thresholds() -> dict[str, Any]:
    """Return the configured Debt-to-Income thresholds."""
    return _load_rules()["dti_thresholds"]


@mcp.tool
def get_regulatory_rules() -> dict[str, Any]:
    """Return the regulatory constraints (age, KYC, restricted locations, ...)."""
    return _load_rules()["regulatory"]


@mcp.tool
def evaluate_dti(monthly_income: float, existing_liabilities: float, new_emi: float) -> dict[str, Any]:
    """Compute the DTI ratio and classify it against the configured thresholds.

    Returns a dict with the DTI value and the assigned risk_level.
    """
    if monthly_income <= 0:
        return {"dti": 1.0, "risk_level": "High", "reason": "non-positive income"}
    dti = (existing_liabilities + new_emi) / monthly_income
    th = _load_rules()["dti_thresholds"]
    if dti <= th["low_max"]:
        level = "Low"
    elif dti <= th["medium_max"]:
        level = "Medium"
    else:
        level = "High"
    return {"dti": round(dti, 4), "risk_level": level}


@mcp.tool
def detect_anomalies(application: dict[str, Any]) -> dict[str, Any]:
    """Apply heuristic anomaly rules to a loan application payload.

    Expects application to include credit_score, loan_amount, income,
    employment_type, age, existing_liabilities and location.
    """
    rules = _load_rules()
    reg = rules["regulatory"]
    flags: list[str] = []

    annual_income = float(application.get("income", 0))
    loan_amount = float(application.get("loan_amount", 0))
    age = int(application.get("age", 0))
    location = str(application.get("location", ""))
    existing_liab = float(application.get("existing_liabilities", 0))
    monthly_income = annual_income / 12 if annual_income else 0

    if annual_income > 0 and loan_amount > 10 * annual_income:
        flags.append("loan_amount exceeds 10x annual income")
    if age < reg["min_age"] or age > reg["max_age"]:
        flags.append(f"age {age} outside [{reg['min_age']}, {reg['max_age']}]")
    if location in reg.get("restricted_locations", []):
        flags.append(f"restricted location: {location}")
    if monthly_income > 0 and existing_liab / monthly_income > 0.60:
        flags.append("existing liabilities exceed 60% of monthly income")

    return {"anomaly_detected": len(flags) > 0, "flags": flags}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=9002)
