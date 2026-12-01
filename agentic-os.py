#!/usr/bin/env python3
"""
agentic-OS Unified Entry Point
==============================
Command-line front door to the pieces that exist in this repo:

- --goal GOAL: run one goal through the planner-to-OMEGA bridge
  (engine/bridge.py PlanToOmegaBridge), the same execution path the
  API server uses, and print the resulting status as JSON.
- --serve: run the REST API server (api/server.py) over HTTP.
- --demo: run the subsystem smoke demo (quickstart.py).

Usage:
    python agentic-os.py --goal "Build a REST API with authentication"
    python agentic-os.py --goal "Create a user authentication system" --max 100
    python agentic-os.py --serve --host 0.0.0.0 --port 8080
    python agentic-os.py --demo
"""

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


def run_goal(goal: str, max_iterations: int) -> int:
    """Execute one goal through PlanToOmegaBridge and print the result as JSON.

    Returns 0 when the bridge reports success, 1 otherwise.
    """
    from engine.bridge import PlanToOmegaBridge

    plan_json = {
        "goal": goal,
        "request_type": "feature_add",
        "steps": ["analyze", "implement", "test"],
        "files_to_create": [],
        "files_to_modify": [],
        "detected_patterns": [],
        "constraints": {},
        "metadata": {"source": "cli"},
    }
    bridge = PlanToOmegaBridge("cli")
    try:
        result = bridge.execute(
            plan_json,
            max_iterations=min(3, max_iterations),
            interactive=False,
        )
        outcome = result.to_dict()
    finally:
        bridge.close()
    print(json.dumps(outcome, indent=2, default=str))
    return 0 if outcome.get("status") == "success" else 1


def run_demo() -> int:
    """Run the quickstart subsystem demo and return its exit code."""
    import quickstart

    return quickstart.main()


def run_serve(host: str, port: int) -> int:
    """Run the REST API server (api/server.py) and return 0 when it stops."""
    from api.server import run_server

    run_server(host=host, port=port)
    return 0


def main() -> int:
    """Parse command-line arguments and dispatch to the selected mode."""
    parser = argparse.ArgumentParser(description="agentic-OS unified entry point")
    parser.add_argument("--goal", default=None, help="Goal to execute through the bridge")
    parser.add_argument("--max", type=int, default=50, help="Maximum iterations for --goal")
    parser.add_argument("--demo", action="store_true", help="Run the subsystem smoke demo")
    parser.add_argument("--serve", action="store_true", help="Run the REST API server")
    parser.add_argument("--host", default="0.0.0.0", help="API server host for --serve")
    parser.add_argument("--port", type=int, default=8080, help="API server port for --serve")
    args = parser.parse_args()

    if args.demo:
        return run_demo()
    if args.serve:
        return run_serve(args.host, args.port)
    if args.goal:
        return run_goal(args.goal, args.max)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
