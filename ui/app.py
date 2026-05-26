"""Streamlit chatbot UI for the Agentic Loan Approval system.

Two views:
  - "New Application" — submit a loan application and watch the multi-agent
    pipeline render the result.
  - "Decision History" — browse every past decision served by the
    microservice. Click any case to reload the full evaluation.

Run:
    streamlit run ui/app.py
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import pandas as pd
import requests
import streamlit as st


API_BASE = os.getenv("LOAN_API_BASE", "http://127.0.0.1:8000")


st.set_page_config(page_title="Agentic Loan Approval", page_icon="🏦", layout="wide")
st.title("🏦 Agentic AI Loan Approval Chatbot")
st.caption(
    "Multi-Agent system — Applicant Profile · Financial Risk · Loan Decision · Compliance & Action. "
    "Backed by LangGraph orchestration over FastMCP servers and Claude Sonnet 4.6."
)


# ─────────────────────────────────────────────────────────────────────────────
# API helpers
# ─────────────────────────────────────────────────────────────────────────────

def _fetch_applicants() -> list[dict]:
    try:
        r = requests.get(f"{API_BASE}/applicants", timeout=5)
        r.raise_for_status()
        return r.json().get("applicants", [])
    except Exception:
        return []


def _fetch_history(limit: int = 200) -> dict:
    r = requests.get(f"{API_BASE}/history", params={"limit": limit}, timeout=15)
    r.raise_for_status()
    return r.json()


def _fetch_case(case_id: str) -> dict:
    r = requests.get(f"{API_BASE}/history/{case_id}", timeout=15)
    r.raise_for_status()
    return r.json()


# ─────────────────────────────────────────────────────────────────────────────
# Sidebar: application form (used by the "New Application" tab)
# ─────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("Submit Application")
    known = _fetch_applicants()
    applicant_options = [a["applicant_id"] for a in known]
    if applicant_options:
        st.markdown("**Seeded applicants:** " + ", ".join(applicant_options))

    with st.form("application_form", clear_on_submit=False):
        applicant_id = st.text_input(
            "Applicant ID", value=applicant_options[0] if applicant_options else "A1001"
        )
        col1, col2 = st.columns(2)
        with col1:
            age = st.number_input("Age", min_value=18, max_value=100, value=32)
            income = st.number_input("Annual Income (₹)", min_value=0.0, value=900000.0, step=10000.0)
            employment_type = st.selectbox(
                "Employment Type",
                ["Salaried", "Self-Employed", "Business", "Contract", "Unemployed", "Retired"],
            )
            credit_score = st.number_input("Credit Score", min_value=300, max_value=900, value=740)
        with col2:
            loan_amount = st.number_input("Loan Amount (₹)", min_value=10000.0, value=1500000.0, step=10000.0)
            loan_tenure = st.number_input("Loan Tenure (months)", min_value=6, max_value=480, value=60)
            existing_liab = st.number_input("Existing Monthly Liabilities (₹)", min_value=0.0, value=15000.0, step=1000.0)
            location = st.text_input("Location", value="Bengaluru")

        submitted = st.form_submit_button("Run multi-agent evaluation 🚀")


if "history" not in st.session_state:
    st.session_state.history = []  # in-session chat-style history
if "selected_case" not in st.session_state:
    st.session_state.selected_case = None


# ─────────────────────────────────────────────────────────────────────────────
# Renderers
# ─────────────────────────────────────────────────────────────────────────────

CLASSIFICATION_COLOR = {
    "Approved": "#1b8e3a",
    "Rejected": "#b3261e",
    "Requires Manual Review": "#a86b00",
}


def _render_decision(result: dict) -> None:
    decision = result["decision"]
    cls = decision["classification"]
    color = CLASSIFICATION_COLOR.get(cls, "#444")
    st.markdown(
        f"### Final Decision: <span style='color:{color}'>**{cls}**</span>",
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Risk Score", f"{decision['risk_score']:.1f} / 100")
    c2.metric("Confidence", f"{decision['confidence_level']*100:.0f}%")
    c3.metric("Case ID", result["compliance"]["case_id"])

    st.markdown("**Explanation**")
    st.write(decision["explanation"])

    st.markdown("**Key Decision Factors**")
    for f in decision["key_decision_factors"]:
        st.markdown(f"- {f}")

    tabs = st.tabs([
        "🧑 Applicant Profile",
        "📊 Financial Risk",
        "✅ Compliance Action",
        "🧾 Audit Trail",
        "🪵 Raw JSON",
    ])
    with tabs[0]:
        st.json(result["profile"])
    with tabs[1]:
        st.json(result["risk"])
    with tabs[2]:
        st.json(result["compliance"])
    with tabs[3]:
        trail = result.get("audit_trail", [])
        if not trail:
            st.info("No audit entries recorded.")
        else:
            for entry in trail:
                ts = entry.get("timestamp", "")
                if "tool" in entry:
                    st.markdown(
                        f"- `{ts}` **{entry['agent']}** called tool "
                        f"`{entry['tool']}` → `{entry.get('result_preview', '')[:120]}`"
                    )
                else:
                    extras = ", ".join(
                        f"{k}={v}" for k, v in entry.items()
                        if k not in {"agent", "status", "timestamp"}
                    )
                    st.markdown(
                        f"- `{ts}` **{entry.get('agent', '?')}** — "
                        f"{entry.get('status', '')} {extras}"
                    )
    with tabs[4]:
        st.code(json.dumps(result, indent=2, default=str), language="json")


# ─────────────────────────────────────────────────────────────────────────────
# Tabs: New Application | Decision History
# ─────────────────────────────────────────────────────────────────────────────

tab_apply, tab_history = st.tabs(["📝 New Application", "📚 Decision History"])


# ── New Application tab ─────────────────────────────────────────────────────

with tab_apply:
    if submitted:
        payload = {
            "applicant_id": applicant_id,
            "age": int(age),
            "income": float(income),
            "employment_type": employment_type,
            "credit_score": int(credit_score),
            "loan_amount": float(loan_amount),
            "loan_tenure_months": int(loan_tenure),
            "existing_liabilities": float(existing_liab),
            "location": location,
            "application_timestamp": datetime.now(timezone.utc).isoformat(),
        }
        st.session_state.history.append({"role": "user", "content": payload})
        with st.spinner("Running multi-agent pipeline… (Profile → Risk → Decision → Compliance)"):
            try:
                r = requests.post(f"{API_BASE}/apply", json=payload, timeout=300)
                r.raise_for_status()
                result = r.json()
                st.session_state.history.append({"role": "assistant", "content": result})
            except Exception as exc:  # noqa: BLE001
                st.error(f"Pipeline error: {exc}")
                st.session_state.history.append({"role": "assistant", "content": {"error": str(exc)}})

    if not st.session_state.history:
        st.info("Fill in the form on the left and click **Run multi-agent evaluation** to start.")

    for entry in reversed(st.session_state.history):
        if entry["role"] == "user":
            with st.chat_message("user"):
                st.markdown(
                    f"**Loan application for `{entry['content']['applicant_id']}`** — "
                    f"₹{entry['content']['loan_amount']:,.0f} over "
                    f"{entry['content']['loan_tenure_months']} months"
                )
                with st.expander("Payload"):
                    st.json(entry["content"])
        else:
            with st.chat_message("assistant"):
                payload = entry["content"]
                if "error" in payload:
                    st.error(payload["error"])
                else:
                    _render_decision(payload)


# ── Decision History tab ────────────────────────────────────────────────────

with tab_history:
    col_a, col_b = st.columns([4, 1])
    col_a.markdown("### 📚 All past decisions served by `/apply`")
    if col_b.button("🔄 Refresh", use_container_width=True):
        st.session_state.selected_case = None
        st.rerun()

    try:
        history = _fetch_history(limit=500)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not fetch history: {exc}")
        st.stop()

    cases = history.get("cases", [])
    if not cases:
        st.info("No decisions on record yet. Submit an application in the **New Application** tab.")
        st.stop()

    # Summary metrics
    counts = {"Approved": 0, "Rejected": 0, "Requires Manual Review": 0}
    for c in cases:
        cls = c.get("classification")
        if cls in counts:
            counts[cls] += 1
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total cases", history.get("count", len(cases)))
    m2.metric("✅ Approved", counts["Approved"])
    m3.metric("🟧 Manual Review", counts["Requires Manual Review"])
    m4.metric("❌ Rejected", counts["Rejected"])

    # Filters
    f1, f2, f3 = st.columns([2, 2, 3])
    classification_filter = f1.multiselect(
        "Classification",
        options=["Approved", "Rejected", "Requires Manual Review"],
        default=[],
    )
    applicants_in_history = sorted({c.get("applicant_id") for c in cases if c.get("applicant_id")})
    applicant_filter = f2.multiselect("Applicant ID", options=applicants_in_history, default=[])
    search_text = f3.text_input("Search case ID contains…", value="")

    filtered = []
    for c in cases:
        if classification_filter and c.get("classification") not in classification_filter:
            continue
        if applicant_filter and c.get("applicant_id") not in applicant_filter:
            continue
        if search_text and search_text.upper() not in (c.get("case_id") or "").upper():
            continue
        filtered.append(c)

    st.markdown(f"**Showing {len(filtered)} of {len(cases)} cases** (newest first)")

    # DataFrame view
    df_rows = []
    for c in filtered:
        df_rows.append({
            "Timestamp": (c.get("timestamp") or "")[:19].replace("T", " "),
            "Case ID": c.get("case_id"),
            "Applicant": c.get("applicant_id"),
            "Classification": c.get("classification"),
            "Risk Score": c.get("risk_score"),
            "Confidence": (
                f"{c['confidence_level']*100:.0f}%"
                if c.get("confidence_level") is not None else "—"
            ),
            "Loan Amount": (
                f"₹{c['loan_amount']:,.0f}"
                if c.get("loan_amount") is not None else "—"
            ),
            "Action": c.get("action_taken"),
            "Full Snapshot": "✓" if c.get("has_full_snapshot") else "—",
        })
    if df_rows:
        st.dataframe(pd.DataFrame(df_rows), use_container_width=True, hide_index=True)

    # Drill-down by case ID
    st.markdown("---")
    case_ids = [c.get("case_id") for c in filtered if c.get("case_id")]
    selected = st.selectbox(
        "Drill into a case → load the full evaluation",
        options=["(none)"] + case_ids,
        index=0,
        key="case_selector",
    )
    if selected and selected != "(none)":
        st.session_state.selected_case = selected

    if st.session_state.selected_case:
        with st.spinner(f"Loading case {st.session_state.selected_case}…"):
            try:
                detail = _fetch_case(st.session_state.selected_case)
            except Exception as exc:  # noqa: BLE001
                st.error(f"Could not load case: {exc}")
                detail = None

        if detail:
            if detail.get("source") == "snapshot":
                _render_decision(detail["case"])
            else:
                st.warning(
                    "No full snapshot was persisted for this case "
                    "(it predates the persistence feature). Showing the "
                    "notification-log trace instead."
                )
                for e in detail.get("entries", []):
                    st.json(e)
