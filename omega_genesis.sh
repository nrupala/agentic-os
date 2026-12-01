#!/usr/bin/env bash
# OMEGA Genesis & Foundation (README phase 1)
# Prepares a fresh checkout: verifies Python, creates the .omega
# working directories the engine expects, and prints the next steps.
# It installs nothing and generates no encryption keys — configure
# OMEGA_ENCRYPTION_KEY and the API keys yourself (see README).
set -euo pipefail

cd "$(dirname "$0")"

echo "== OMEGA Genesis =="

if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 is required" >&2
    exit 1
fi

python3 - <<'PYEOF'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("ERROR: Python 3.10+ is required")
print(f"Python {sys.version.split()[0]} OK")
PYEOF

mkdir -p .omega/encryptions .omega/phases
echo ".omega working directories ready"

if [ -z "${OMEGA_ENCRYPTION_KEY:-}" ]; then
    echo "NOTE: OMEGA_ENCRYPTION_KEY is not set; encryption calls will fail closed until it is."
fi
if [ -z "${AGENTIC_OS_API_KEYS:-}" ] && [ -z "${AGENTIC_OS_ADMIN_API_KEYS:-}" ]; then
    echo "NOTE: no API keys configured; the API will reject every authenticated request."
fi

echo "Next steps:"
echo "  python quickstart.py        # subsystem smoke demo"
echo "  python integration_test.py  # full test suite"
echo "  python agentic-os.py --serve  # REST API server"
