"""DecisionSynthesis MCP Server.

Provides tools that the Loan Decision Agent uses to combine the profile
analysis and risk analysis into a deterministic risk score and a
recommended classification (which the LLM then explains).

Run:
    python -m mcp_servers.decision_synthesis
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP


mcp = FastMCP("DecisionSynthesis")


_RISK_WEIGHT = {"Low": 0, "Medium": 1, "High": 2}


@mcp.tool
def compute_risk_score(
    credit_score_risk: str,
    loan_amount_risk: str,
    dti_risk: str,
    employment_risk: str,
    income_stability_score: float,
    anomaly_detected: bool,
    completeness_score: float,
) -> dict[str, Any]:
    """Aggregate weighted risk signals into a 0-100 risk score.

    Higher means riskier. Anomalies push the score above 70.
    """
    base = 0
    base += _RISK_WEIGHT.get(credit_score_risk, 2) * 18
    base += _RISK_WEIGHT.get(loan_amount_risk, 2) * 12
    base += _RISK_WEIGHT.get(dti_risk, 2) * 18
    base += _RISK_WEIGHT.get(employment_risk, 2) * 10
    base += (1.0 - max(0.0, min(1.0, income_stability_score))) * 12
    base += (1.0 - max(0.0, min(1.0, completeness_score))) * 10
    if anomaly_detected:
        base = max(base, 70) + 10
    return {"risk_score": round(min(100.0, base), 2)}


@mcp.tool
def classify_decision(risk_score: float, anomaly_detected: bool, kyc_verified: bool) -> dict[str, Any]:
    """Map a risk score + hard gates into a classification.

    Hard gates (KYC failure, anomalies) force "Requires Manual Review" or
    "Rejected" regardless of the risk score.
    """
    if not kyc_verified:
        return {
            "classification": "Requires Manual Review",
            "confidence_level": 0.95,
            "reason": "KYC not verified — manual review mandated",
        }
    if risk_score >= 80:
        return {"classification": "Rejected", "confidence_level": 0.9, "reason": "risk_score >= 80"}
    if risk_score >= 55 or anomaly_detected:
        return {
            "classification": "Requires Manual Review",
            "confidence_level": 0.8,
            "reason": "risk_score in review band or anomaly flagged",
        }
    return {"classification": "Approved", "confidence_level": 0.88, "reason": "risk_score < 55, no anomalies"}


@mcp.tool
def extract_key_factors(
    credit_score_risk: str,
    loan_amount_risk: str,
    dti_risk: str,
    employment_risk: str,
    anomaly_flags: list[str],
    completeness_flags: list[str],
) -> dict[str, Any]:
    """Return the top decision factors that drove the outcome."""
    factors: list[str] = []
    if credit_score_risk == "High":
        factors.append("High credit-score risk")
    if loan_amount_risk == "High":
        factors.append("High loan-amount risk")
    if dti_risk == "High":
        factors.append("High debt-to-income ratio")
    if employment_risk == "High":
        factors.append("High employment risk")
    if anomaly_flags:
        factors.append(f"{len(anomaly_flags)} anomaly flag(s)")
    if completeness_flags:
        factors.append(f"{len(completeness_flags)} application completeness gap(s)")
    if not factors:
        factors.append("All key risk indicators within acceptable thresholds")
    return {"key_decision_factors": factors[:6]}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=9003)
