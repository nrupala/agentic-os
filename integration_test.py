#!/usr/bin/env python3
"""
agentic-OS Integration Test Runner
==================================
Verifies the subsystems in this repository by running the repo's
own pytest suite (tests/, agentic_os/omega/tests/, omegacode/tests/)
in a subprocess and exiting with the suite's exit code.

Usage:
    python integration_test.py

Exit code 0 means every collected test passed (skips allowed);
any other code is the pytest exit code.
"""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
TEST_TARGETS = ["tests", "agentic_os/omega/tests", "omegacode/tests"]


def main() -> int:
    """Run the repo pytest suite and return its exit code."""
    command = [sys.executable, "-m", "pytest", *TEST_TARGETS, "-q"]
    print(f"Running: {' '.join(command)}")
    completed = subprocess.run(command, cwd=str(PROJECT_ROOT))
    if completed.returncode == 0:
        print("Integration test: all subsystems verified by the test suite")
    else:
        print(f"Integration test: FAILED (pytest exit code {completed.returncode})")
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
