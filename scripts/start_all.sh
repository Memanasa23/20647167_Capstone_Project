#!/usr/bin/env bash
# Launch the full Agentic Loan Approval stack:
#   - 4 MCP servers (ports 9001-9004)
#   - FastAPI microservice (port 8000)
#   - Streamlit chatbot UI (port 8501)
#
# Logs go to logs/<service>.log. PIDs go to logs/<service>.pid.
# Run scripts/stop_all.sh to shut everything down.

set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"
mkdir -p logs

start() {
  local name="$1"; shift
  local logfile="$ROOT/logs/$name.log"
  local pidfile="$ROOT/logs/$name.pid"
  if [[ -f "$pidfile" ]] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
    echo "[skip] $name already running (pid $(cat "$pidfile"))"
    return
  fi
  echo "[start] $name -> $logfile"
  ( "$@" >"$logfile" 2>&1 & echo $! > "$pidfile" )
}

# 1. MCP servers
start applicant_db        python3 -m mcp_servers.applicant_db
start risk_rules_db       python3 -m mcp_servers.risk_rules_db
start decision_synthesis  python3 -m mcp_servers.decision_synthesis
start notification_system python3 -m mcp_servers.notification_system

# Give the MCP servers a moment to bind.
sleep 2

# 2. Microservice
start microservice python3 -m uvicorn microservice.api:app --host 0.0.0.0 --port 8000

# 3. UI
start streamlit_ui python3 -m streamlit run ui/app.py --server.port 8501 --server.headless true

sleep 2
echo
echo "All services launched."
echo "  Chatbot UI : http://127.0.0.1:8501"
echo "  API docs   : http://127.0.0.1:8000/docs"
echo "  Logs       : $ROOT/logs/"
echo
echo "Stop everything with: scripts/stop_all.sh"
