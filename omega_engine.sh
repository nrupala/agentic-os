#!/usr/bin/env bash
# OMEGA Never-Quit Orchestrator (README phase 4)
# Supervises the agentic-OS API server: restarts it whenever it
# exits, with a short backoff, until this script itself is stopped
# (Ctrl-C / SIGTERM). Every restart is timestamped on stdout.
set -u

cd "$(dirname "$0")"

BACKOFF_SECONDS="${OMEGA_RESTART_BACKOFF:-5}"

echo "== OMEGA Engine: supervising agentic-os.py --serve =="
while true; do
    echo "[$(date -Iseconds)] starting API server"
    python3 agentic-os.py --serve --host "${OMEGA_HOST:-0.0.0.0}" --port "${OMEGA_PORT:-8080}"
    status=$?
    echo "[$(date -Iseconds)] server exited with status ${status}; restarting in ${BACKOFF_SECONDS}s"
    sleep "${BACKOFF_SECONDS}"
done
