"""LangGraph orchestration engine.

Coordinates the four domain agents in a deterministic pipeline and
threads the running audit trail through the graph state.

Flow:

    applicant_profile  ──►  financial_risk  ──►  loan_decision  ──►  compliance
                                                                          │
                                                                          ▼
                                                                        END
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from agents import (
    applicant_profile_agent,
    compliance_agent,
    financial_risk_agent,
    loan_decision_agent,
)
from models.schemas import (
    ApplicantProfile,
    ComplianceAction,
    FinancialRiskAnalysis,
    LoanApplication,
    LoanDecision,
    LoanEvaluationResult,
)


class LoanGraphState(TypedDict, total=False):
    application: LoanApplication
    profile: ApplicantProfile
    risk: FinancialRiskAnalysis
    decision: LoanDecision
    compliance: ComplianceAction
    audit_trail: list[dict[str, Any]]


def _stamp(state: LoanGraphState, agent: str, status: str, **extra: Any) -> None:
    state.setdefault("audit_trail", []).append(
        {
            "agent": agent,
            "status": status,
            "timestamp": datetime.utcnow().isoformat(),
            **extra,
        }
    )


async def _node_profile(state: LoanGraphState) -> dict[str, Any]:
    audit = state.setdefault("audit_trail", [])
    _stamp(state, "ApplicantProfileAgent", "started")
    profile = await applicant_profile_agent.run(state["application"], audit=audit)
    _stamp(state, "ApplicantProfileAgent", "completed", employment_risk=profile.employment_risk)
    return {"profile": profile, "audit_trail": audit}


async def _node_risk(state: LoanGraphState) -> dict[str, Any]:
    audit = state.setdefault("audit_trail", [])
    _stamp(state, "FinancialRiskAgent", "started")
    risk = await financial_risk_agent.run(state["application"], state["profile"], audit=audit)
    _stamp(state, "FinancialRiskAgent", "completed",
           dti=risk.debt_to_income_ratio, anomaly=risk.anomaly_detected)
    return {"risk": risk, "audit_trail": audit}


async def _node_decision(state: LoanGraphState) -> dict[str, Any]:
    audit = state.setdefault("audit_trail", [])
    _stamp(state, "LoanDecisionAgent", "started")
    decision = await loan_decision_agent.run(
        state["application"], state["profile"], state["risk"], audit=audit
    )
    _stamp(state, "LoanDecisionAgent", "completed",
           classification=decision.classification, risk_score=decision.risk_score)
    return {"decision": decision, "audit_trail": audit}


async def _node_compliance(state: LoanGraphState) -> dict[str, Any]:
    audit = state.setdefault("audit_trail", [])
    _stamp(state, "ComplianceAgent", "started")
    compliance = await compliance_agent.run(
        state["application"], state["profile"], state["risk"], state["decision"], audit=audit,
    )
    _stamp(state, "ComplianceAgent", "completed", case_id=compliance.case_id)
    return {"compliance": compliance, "audit_trail": audit}


def build_graph():
    graph = StateGraph(LoanGraphState)
    graph.add_node("applicant_profile", _node_profile)
    graph.add_node("financial_risk", _node_risk)
    graph.add_node("loan_decision", _node_decision)
    graph.add_node("compliance", _node_compliance)

    graph.set_entry_point("applicant_profile")
    graph.add_edge("applicant_profile", "financial_risk")
    graph.add_edge("financial_risk", "loan_decision")
    graph.add_edge("loan_decision", "compliance")
    graph.add_edge("compliance", END)
    return graph.compile()


_COMPILED = None


def get_graph():
    global _COMPILED
    if _COMPILED is None:
        _COMPILED = build_graph()
    return _COMPILED


async def evaluate_application(application: LoanApplication) -> LoanEvaluationResult:
    graph = get_graph()
    initial: LoanGraphState = {"application": application, "audit_trail": []}
    final_state = await graph.ainvoke(initial)
    return LoanEvaluationResult(
        application=final_state["application"],
        profile=final_state["profile"],
        risk=final_state["risk"],
        decision=final_state["decision"],
        compliance=final_state["compliance"],
        audit_trail=final_state.get("audit_trail", []),
    )
