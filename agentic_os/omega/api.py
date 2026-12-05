# Copyright © 2026 2351485 ALBERTA INC.
# SPDX-License-Identifier: AGPL-3.0-only

import argparse
import http.server
import json
import os
from pathlib import Path
import threading
import time
import urllib.parse
import uuid

from agentic_os.omega.core.engine import OmegaForgeEngine
from agentic_os.omega.core.llm_provider import create_thought_provider
from agentic_os.omega.core.llm_verifier import create_verifier_provider
from agentic_os.omega.core.state import StepStatus
from agentic_os.omega.core.ledger_summary import summarize_ledger_entries, format_ledger_markdown
from agentic_os.omega.core.memory import SemanticMemory

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class OmegaHTTPServer(http.server.ThreadingHTTPServer):
    def __init__(
        self,
        server_address,
        request_handler_class,
        runs_root,
        memory,
        thought_provider_factory,
        verifier_provider_factory,
        api_key,
        custom_factories,
    ):
        super().__init__(server_address, request_handler_class)
        self.runs_root = Path(runs_root)
        self.runs_root.mkdir(parents=True, exist_ok=True)
        self.memory = memory
        self.memory_lock = threading.Lock()
        self.thought_provider_factory = thought_provider_factory
        self.verifier_provider_factory = verifier_provider_factory
        self.api_key = api_key
        self.custom_factories = custom_factories
        self.runs = {}
        self.runs_lock = threading.Lock()


class OmegaRequestHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Quiet handler: suppress standard stderr logging
        pass

    def _send_json(self, status_code: int, data: dict):
        payload = json.dumps(data, default=str).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _parse_json_body(self):
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length)
        return json.loads(body.decode("utf-8"))

    def _check_auth(self) -> bool:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        if path == "/health":
            return True
        if self.server.api_key:
            auth_header = self.headers.get("X-Omega-Api-Key")
            if auth_header != self.server.api_key:
                self._send_json(401, {"error": "unauthorized"})
                return False
        return True

    def _format_run_status(self, record: dict) -> dict:
        engine = record.get("engine")
        error = record.get("error")
        if error is not None:
            status = "FAIL"
        elif engine is None:
            status = "PENDING"
        else:
            st = engine.state.status
            status = st.value if hasattr(st, "value") else str(st)
        iterations = (
            (engine.state.current_iteration or 0)
            if (engine and hasattr(engine, "state"))
            else 0
        )
        return {
            "run_id": record["run_id"],
            "objective": record["objective"],
            "status": status,
            "iterations": iterations,
            "error": error,
        }

    def do_GET(self):
        if not self._check_auth():
            return

        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        parts = [p for p in path.split("/") if p]

        if path == "/health":
            self._send_json(200, {"status": "ok"})
            return

        # /v1/runs/{id}
        if len(parts) == 3 and parts[0] == "v1" and parts[1] == "runs":
            run_id = parts[2]
            with self.server.runs_lock:
                record = self.server.runs.get(run_id)
            if not record:
                self._send_json(404, {"error": "run not found"})
                return
            self._send_json(200, self._format_run_status(record))
            return

        # /v1/runs/{id}/ledger
        if len(parts) == 4 and parts[0] == "v1" and parts[1] == "runs" and parts[3] == "ledger":
            run_id = parts[2]
            with self.server.runs_lock:
                record = self.server.runs.get(run_id)
            if not record:
                self._send_json(404, {"error": "run not found"})
                return

            ledger_file = record["workspace"] / ".omega_ledger.json"
            entries = []
            if ledger_file.is_file():
                try:
                    with open(ledger_file, "r", encoding="utf-8") as f:
                        loaded = json.load(f)
                        if isinstance(loaded, list):
                            entries = loaded
                except Exception:
                    entries = []

            summary = summarize_ledger_entries(entries)
            self._send_json(200, {
                "run_id": run_id,
                "summary": summary,
                "entries": entries,
            })
            return

        # /v1/runs/{id}/stream
        if len(parts) == 4 and parts[0] == "v1" and parts[1] == "runs" and parts[3] == "stream":
            run_id = parts[2]
            with self.server.runs_lock:
                record = self.server.runs.get(run_id)
            if not record:
                self._send_json(404, {"error": "run not found"})
                return

            self._stream_run_events(record)
            return

        # /v1/memory
        if len(parts) == 2 and parts[0] == "v1" and parts[1] == "memory":
            if self.server.memory is None:
                self._send_json(501, {"error": "memory not configured"})
                return
            query_params = urllib.parse.parse_qs(parsed.query)
            with self.server.memory_lock:
                if "q" in query_params and query_params["q"]:
                    results = self.server.memory.search(query_params["q"][0])
                    self._send_json(200, {"results": results})
                else:
                    entries = self.server.memory.all()
                    self._send_json(200, {"entries": entries})
            return

        # /v1/memory/{key}
        if len(parts) == 3 and parts[0] == "v1" and parts[1] == "memory":
            if self.server.memory is None:
                self._send_json(501, {"error": "memory not configured"})
                return
            key = urllib.parse.unquote(parts[2])
            with self.server.memory_lock:
                entry = self.server.memory.get(key)
            if entry is None:
                self._send_json(404, {"error": f"key '{key}' not found"})
                return
            self._send_json(200, {"key": key, "entry": entry})
            return

        self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if not self._check_auth():
            return

        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        parts = [p for p in path.split("/") if p]

        # POST /v1/runs
        if parts == ["v1", "runs"]:
            if not self.server.custom_factories and "GEMINI_API_KEY" not in os.environ:
                self._send_json(503, {"error": "GEMINI_API_KEY is not set"})
                return

            try:
                body = self._parse_json_body()
            except Exception:
                self._send_json(400, {"error": "invalid JSON"})
                return

            if not isinstance(body, dict):
                self._send_json(400, {"error": "invalid JSON"})
                return

            objective = body.get("objective")
            if not objective or not isinstance(objective, str) or not objective.strip():
                self._send_json(400, {"error": "objective is required"})
                return

            max_iterations = body.get("max_iterations", 10)
            if not isinstance(max_iterations, int) or max_iterations <= 0:
                max_iterations = 10

            run_id = uuid.uuid4().hex[:12]
            workspace = self.server.runs_root / run_id
            workspace.mkdir(parents=True, exist_ok=True)

            record = {
                "run_id": run_id,
                "objective": objective.strip(),
                "workspace": workspace,
                "thread": None,
                "engine": None,
                "error": None,
                "created_at": time.time(),
            }

            def _worker():
                try:
                    tp = self.server.thought_provider_factory()
                    try:
                        vp = self.server.verifier_provider_factory(objective=record["objective"])
                    except TypeError:
                        vp = self.server.verifier_provider_factory()

                    engine = OmegaForgeEngine(
                        session_id=record["run_id"],
                        objective=record["objective"],
                        workspace_dir=str(record["workspace"]),
                        max_iterations=max_iterations,
                    )
                    record["engine"] = engine
                    executor = lambda thought: engine.dispatcher.execute_command(
                        thought.proposed_action, cwd=str(record["workspace"])
                    )
                    engine.run_until_complete(tp, executor, vp)
                except Exception as exc:
                    record["error"] = str(exc)

            worker_thread = threading.Thread(target=_worker, daemon=True)
            record["thread"] = worker_thread
            with self.server.runs_lock:
                self.server.runs[run_id] = record
            worker_thread.start()

            self._send_json(202, self._format_run_status(record))
            return

        # POST /v1/memory
        if parts == ["v1", "memory"]:
            if self.server.memory is None:
                self._send_json(501, {"error": "memory not configured"})
                return

            try:
                body = self._parse_json_body()
            except Exception:
                self._send_json(400, {"error": "invalid JSON"})
                return

            if not isinstance(body, dict) or "key" not in body or "value" not in body or body["value"] is None:
                self._send_json(400, {"error": "key and value are required"})
                return

            key = str(body["key"])
            value = body["value"]
            tags = body.get("tags")
            if tags is not None and not isinstance(tags, list):
                tags = [str(tags)]

            with self.server.memory_lock:
                self.server.memory.put(key, value, tags=tags)
                entry = self.server.memory.get(key)
            self._send_json(201, {"key": key, "entry": entry})
            return

        self._send_json(404, {"error": "not found"})

    def do_DELETE(self):
        if not self._check_auth():
            return

        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        parts = [p for p in path.split("/") if p]

        # DELETE /v1/memory/{key}
        if len(parts) == 3 and parts[0] == "v1" and parts[1] == "memory":
            if self.server.memory is None:
                self._send_json(501, {"error": "memory not configured"})
                return
            key = urllib.parse.unquote(parts[2])
            with self.server.memory_lock:
                try:
                    self.server.memory.delete(key)
                except Exception:
                    pass
            self._send_json(200, {"deleted": key})
            return

        self._send_json(404, {"error": "not found"})

    def _stream_run_events(self, record: dict):
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError):
            return

        def send_event(data_dict: dict):
            line = f"data: {json.dumps(data_dict, default=str)}\n\n".encode("utf-8")
            self.wfile.write(line)
            self.wfile.flush()

        emitted_steps = 0
        while True:
            try:
                if record["error"] is not None:
                    iterations = (
                        record["engine"].state.current_iteration
                        if (record["engine"] and hasattr(record["engine"], "state"))
                        else 0
                    )
                    send_event({
                        "type": "final",
                        "status": "FAIL",
                        "iterations": iterations or 0,
                    })
                    break

                engine = record.get("engine")
                if engine is not None:
                    steps = getattr(engine.state, "steps", [])
                    while emitted_steps < len(steps):
                        step = steps[emitted_steps]
                        st = getattr(step, "status", None)
                        status_val = st.value if hasattr(st, "value") else str(st)
                        thought = getattr(step, "thought", None)
                        action = getattr(thought, "proposed_action", None) if thought else None
                        verification = getattr(step, "verification", None)
                        verdict = getattr(verification, "passed", None) if verification else None
                        diagnostic = getattr(verification, "diagnostic_message", None) if verification else None

                        send_event({
                            "type": "step",
                            "iteration": getattr(step, "iteration", emitted_steps + 1),
                            "status": status_val,
                            "action": action,
                            "verdict": verdict,
                            "diagnostic": diagnostic,
                        })
                        emitted_steps += 1

                    engine_status = engine.state.status
                    status_val = (
                        engine_status.value
                        if hasattr(engine_status, "value")
                        else str(engine_status)
                    )
                    thread_alive = record["thread"].is_alive() if record["thread"] else False
                    if status_val in ("PASS", "FAIL", "HALTED") or not thread_alive:
                        send_event({
                            "type": "final",
                            "status": "FAIL" if record["error"] else status_val,
                            "iterations": engine.state.current_iteration or 0,
                        })
                        break
                else:
                    thread_alive = record["thread"].is_alive() if record["thread"] else False
                    if not thread_alive:
                        send_event({
                            "type": "final",
                            "status": "FAIL",
                            "iterations": 0,
                        })
                        break

                time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError):
                break

        self.close_connection = True


def build_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    runs_root="omega_runs",
    memory_file=None,
    thought_provider_factory=create_thought_provider,
    verifier_provider_factory=create_verifier_provider,
    api_key: str | None = None,
) -> OmegaHTTPServer:
    if api_key is None:
        api_key = os.environ.get("OMEGA_API_KEY")

    if host not in LOOPBACK_HOSTS and not api_key:
        raise ValueError("Refusing to bind non-loopback interface without an API key")

    memory = SemanticMemory(memory_file) if memory_file else None
    custom_factories = (
        thought_provider_factory is not create_thought_provider
        or verifier_provider_factory is not create_verifier_provider
    )

    return OmegaHTTPServer(
        server_address=(host, port),
        request_handler_class=OmegaRequestHandler,
        runs_root=runs_root,
        memory=memory,
        thought_provider_factory=thought_provider_factory,
        verifier_provider_factory=verifier_provider_factory,
        api_key=api_key,
        custom_factories=custom_factories,
    )


def main():
    parser = argparse.ArgumentParser(description="Omega HTTP API Server")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8765, help="Port to listen on")
    parser.add_argument("--runs-root", default="omega_runs", help="Directory for run workspaces")
    parser.add_argument("--memory-file", default=None, help="Path to SemanticMemory JSON file")
    args = parser.parse_args()

    server = build_server(
        host=args.host,
        port=args.port,
        runs_root=args.runs_root,
        memory_file=args.memory_file,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
