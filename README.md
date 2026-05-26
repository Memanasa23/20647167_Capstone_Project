# Agentic AI Intelligent Loan Approval System

A reference implementation of the case study: a multi-agent system that
classifies a loan application as **Approved / Rejected / Requires Manual
Review** using LangGraph orchestration, FastMCP-backed tool servers and
Anthropic Claude Sonnet 4.6.

## Architecture

```
┌────────────────────────┐
│ Streamlit Chatbot UI   │  ui/app.py (port 8501)
└──────────┬─────────────┘
           │ HTTP
           ▼
┌────────────────────────┐
│ FastAPI Microservice   │  microservice/api.py (port 8000)
│   POST /apply          │
└──────────┬─────────────┘
           │ in-process call
           ▼
┌──────────────────────────────────────────────────────────────────┐
│  LangGraph Orchestration Engine  (orchestrator/graph.py)         │
│                                                                  │
│  applicant_profile ─► financial_risk ─► loan_decision ─► compliance
│        │                  │                  │              │    │
│        ▼                  ▼                  ▼              ▼    │
│  Claude Sonnet 4.6 tool-use loops, one MCP server per agent      │
└──────┬───────────────┬──────────────────┬────────────────┬──────┘
       │               │                  │                │
       ▼               ▼                  ▼                ▼
  ApplicantDB     RiskRulesDB       DecisionSynthesis   NotificationSystem
  :9001           :9002             :9003               :9004
  (FastMCP)       (FastMCP)         (FastMCP)           (FastMCP)
```

### Agents

| # | Agent                          | MCP Server          | Output schema (`models/schemas.py`) |
|---|--------------------------------|---------------------|-------------------------------------|
| 1 | Applicant Profile Agent        | `ApplicantDB`       | `ApplicantProfile`                  |
| 2 | Financial Risk Analysis Agent  | `RiskRulesDB`       | `FinancialRiskAnalysis`             |
| 3 | Loan Decision Agent            | `DecisionSynthesis` | `LoanDecision`                      |
| 4 | Compliance & Action Agent      | `NotificationSystem`| `ComplianceAction`                  |

Each agent runs a full Anthropic tool-use loop: it lists the MCP server's
tools, exposes them as Claude tools, and lets Claude decide which tools
to call before emitting a structured JSON answer that's validated against
the Pydantic schema.

## Layout

```
case_study.txt              the original brief
models/schemas.py           shared Pydantic models
data/                       seed data for ApplicantDB and RiskRulesDB
mcp_servers/                4 FastMCP servers (one per agent)
agents/                     4 agent implementations + shared MCP runtime
orchestrator/graph.py       LangGraph state graph
microservice/api.py         FastAPI front door (POST /apply)
ui/app.py                   Streamlit chatbot UI
scripts/start_all.sh        boot every service
scripts/stop_all.sh         shut everything down
scripts/smoke_test.py       end-to-end CLI test
logs/                       per-service log + pid files
```

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
```

Optional overrides live in `.env.example`.

## Run the whole stack

```bash
./scripts/start_all.sh
# Chatbot UI : http://127.0.0.1:8501
# API docs   : http://127.0.0.1:8000/docs
./scripts/stop_all.sh
```

## Try it from the CLI

After `./scripts/start_all.sh` (or just the four MCP servers):

```bash
python -m scripts.smoke_test A1001   # excellent applicant -> Approved
python -m scripts.smoke_test A1002   # marginal applicant  -> Manual Review
python -m scripts.smoke_test A1005   # poor applicant       -> Rejected
```

## API

`POST /apply` accepts a `LoanApplication`:

```json
{
  "applicant_id": "A1001",
  "age": 34,
  "income": 1140000,
  "employment_type": "Salaried",
  "credit_score": 765,
  "loan_amount": 1200000,
  "loan_tenure_months": 60,
  "existing_liabilities": 12000,
  "location": "Bengaluru"
}
```

Response is a `LoanEvaluationResult` with `application`, `profile`, `risk`,
`decision`, `compliance` and a per-tool-call `audit_trail`.

## Explainability & audit

Every agent contributes its tool calls (name, arguments, truncated result)
to `audit_trail`. The Streamlit UI renders the trail under the
**Audit Trail** tab. The `NotificationSystem` MCP server additionally
persists an append-only log at `logs/notifications.log` (open_case →
send_notification → record_action).

## Tech stack

- Chatbot UI: Streamlit
- Microservice: FastAPI + Uvicorn
- Orchestration: LangGraph (StateGraph), LangChain
- MCP Framework: FastMCP (streamable-http transport)
- LLM: Anthropic Claude Sonnet 4.6 (`claude-sonnet-4-6`)
- Agent loop: Anthropic Python SDK tool-use
- Python 3.12+

## Live-modification checklist (for evaluation)

- **Change a risk band** → edit [data/risk_rules.json](data/risk_rules.json); the
  `Financial Risk` agent picks it up on the next request — no restart needed
  for the rules; restart the `risk_rules_db` MCP only if you change tool code.
- **Tighten the decision cut-offs** → edit
  [mcp_servers/decision_synthesis.py](mcp_servers/decision_synthesis.py) and
  restart that MCP server only.
- **Add a new agent** → drop a file in [agents/](agents/), wire it into
  [orchestrator/graph.py](orchestrator/graph.py) as a new node and edge.
- **Swap the LLM** → set `LOAN_AGENT_MODEL` in env (or `.env`).
