"""Shared Pydantic schemas for the Loan Approval system."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


EmploymentType = Literal["Salaried", "Self-Employed", "Business", "Contract", "Unemployed", "Retired"]
Classification = Literal["Approved", "Rejected", "Requires Manual Review"]


class LoanApplication(BaseModel):
    applicant_id: str = Field(..., description="Unique applicant identifier")
    age: int = Field(..., ge=18, le=100)
    income: float = Field(..., ge=0, description="Gross annual income")
    employment_type: EmploymentType
    credit_score: int = Field(..., ge=300, le=900)
    loan_amount: float = Field(..., gt=0)
    loan_tenure_months: int = Field(..., gt=0, le=480)
    existing_liabilities: float = Field(0.0, ge=0, description="Outstanding monthly debt obligations")
    location: str
    application_timestamp: datetime = Field(default_factory=datetime.utcnow)


class ApplicantProfile(BaseModel):
    income_stability_score: float = Field(..., ge=0, le=1)
    employment_risk: Literal["Low", "Medium", "High"]
    credit_history_summary: str
    application_completeness_flags: list[str] = Field(default_factory=list)
    notes: str = ""


class FinancialRiskAnalysis(BaseModel):
    debt_to_income_ratio: float
    credit_score_risk_level: Literal["Low", "Medium", "High"]
    loan_amount_risk: Literal["Low", "Medium", "High"]
    anomaly_detected: bool
    anomaly_details: str = ""
    reasoning: str


class LoanDecision(BaseModel):
    classification: Classification
    risk_score: float = Field(..., ge=0, le=100)
    confidence_level: float = Field(..., ge=0, le=1)
    key_decision_factors: list[str]
    explanation: str


class ComplianceAction(BaseModel):
    action_taken: str
    notification_sent: bool
    case_id: str
    timestamp: datetime
    summary: str


class LoanEvaluationResult(BaseModel):
    """Final aggregated outcome returned by the orchestrator."""

    application: LoanApplication
    profile: ApplicantProfile
    risk: FinancialRiskAnalysis
    decision: LoanDecision
    compliance: ComplianceAction
    audit_trail: list[dict[str, Any]] = Field(default_factory=list)
