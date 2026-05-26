#!/usr/bin/env bash
# Stop every service started by scripts/start_all.sh.

set -u

cd "$(dirname "$0")/.."
ROOT="$(pwd)"

for pidfile in "$ROOT"/logs/*.pid; do
  [[ -e "$pidfile" ]] || continue
  name="$(basename "$pidfile" .pid)"
  pid="$(cat "$pidfile" 2>/dev/null || true)"
  if [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null; then
    echo "[stop] $name (pid $pid)"
    kill "$pid" 2>/dev/null || true
  else
    echo "[skip] $name (no live process)"
  fi
  rm -f "$pidfile"
done
