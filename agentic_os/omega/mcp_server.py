# Copyright © 2026 2351485 ALBERTA INC.
# SPDX-License-Identifier: AGPL-3.0-only

import argparse
import http.server
import json
import os
import queue
import sys
import threading
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Union
import uuid

from agentic_os.omega.core.engine import OmegaForgeEngine
from agentic_os.omega.core.ledger_summary import (
    format_ledger_markdown,
    summarize_ledger_entries,
)
from agentic_os.omega.core.llm_provider import create_thought_provider
from agentic_os.omega.core.llm_verifier import create_verifier_provider
from agentic_os.omega.core.memory import SemanticMemory


class OmegaMCPServer:
    """Core JSON-RPC 2.0 MCP server for the Omegacode forge engine."""

    def __init__(
        self,
        runs_root: Union[str, Path] = "omega_runs",
        memory_file: Optional[Union[str, Path]] = None,
        thought_provider_factory: Callable[..., Any] = create_thought_provider,
        verifier_provider_factory: Callable[..., Any] = create_verifier_provider,
    ) -> None:
        self.runs_root = Path(runs_root)
        self.runs_root.mkdir(parents=True, exist_ok=True)
        self.memory_file = memory_file
        self.memory = SemanticMemory(str(memory_file)) if memory_file else None
        self.thought_provider_factory = thought_provider_factory
        self.verifier_provider_factory = verifier_provider_factory
        self._default_thought_factory = thought_provider_factory is create_thought_provider
        self._default_verifier_factory = verifier_provider_factory is create_verifier_provider

    def handle_message(self, msg: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(msg, dict) or "method" not in msg or not isinstance(msg["method"], str):
            msg_id = msg.get("id") if isinstance(msg, dict) else None
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32600, "message": "Invalid Request"},
            }

        if "id" not in msg:
            # Notifications receive no response
            return None

        msg_id = msg["id"]
        method = msg["method"]
        params = msg.get("params") or {}

        if method == "initialize":
            protocol_version = params.get("protocolVersion", "2024-11-05")
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": protocol_version,
                    "capabilities": {"tools": {}, "resources": {}},
                    "serverInfo": {"name": "omegacode", "version": "0.1.0"},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "tools": [
                        {
                            "name": "omega_run_objective",
                            "description": "Run an objective through the Omegacode forge engine and return the final status.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "objective": {"type": "string"},
                                    "max_iterations": {"type": "integer", "default": 10},
                                },
                                "required": ["objective"],
                            },
                        },
                        {
                            "name": "omega_query_memory",
                            "description": "Query semantic memory for relevant entries.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {"query": {"type": "string"}},
                                "required": ["query"],
                            },
                        },
                        {
                            "name": "omega_read_ledger",
                            "description": "Read and summarize ledger entries from a workspace.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {"workspace": {"type": "string"}},
                                "required": ["workspace"],
                            },
                        },
                    ]
                },
            }

        if method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments") or {}

            if tool_name == "omega_run_objective":
                return self._call_run_objective(msg_id, arguments)
            if tool_name == "omega_query_memory":
                return self._call_query_memory(msg_id, arguments)
            if tool_name == "omega_read_ledger":
                return self._call_read_ledger(msg_id, arguments)

            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32602, "message": f"Unknown tool: {tool_name}"},
            }

        if method == "resources/list":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "resources": [
                        {
                            "uri": "omega://memory/semantic",
                            "name": "Semantic Memory",
                            "mimeType": "application/json",
                        },
                        {
                            "uri": "omega://ledger/{run_id}",
                            "name": "Run Ledger",
                            "mimeType": "text/markdown",
                        },
                    ]
                },
            }

        if method == "resources/read":
            uri = params.get("uri")
            if uri == "omega://memory/semantic":
                text = json.dumps(self.memory.all()) if self.memory is not None else "[]"
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": text,
                            }
                        ]
                    },
                }

            if isinstance(uri, str) and uri.startswith("omega://ledger/"):
                run_id = uri[len("omega://ledger/"):]
                run_dir = self.runs_root / run_id
                if not run_dir.is_dir():
                    return {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {"code": -32602, "message": f"Resource not found: {uri}"},
                    }
                ledger_path = run_dir / ".omega_ledger.json"
                try:
                    with open(ledger_path, "r", encoding="utf-8") as f:
                        entries = json.load(f)
                        if not isinstance(entries, list):
                            entries = []
                except Exception:
                    entries = []
                summary = summarize_ledger_entries(entries)
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "text/markdown",
                                "text": format_ledger_markdown(summary),
                            }
                        ]
                    },
                }

            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32602, "message": f"Resource not found: {uri}"},
            }

        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def _call_run_objective(self, msg_id: Any, arguments: Dict[str, Any]) -> Dict[str, Any]:
        objective = arguments.get("objective")
        max_iterations = arguments.get("max_iterations", 10)

        if not objective or not isinstance(objective, str):
            return self._tool_error(msg_id, "objective is required")

        if (self._default_thought_factory or self._default_verifier_factory) and "GEMINI_API_KEY" not in os.environ:
            return self._tool_error(msg_id, "GEMINI_API_KEY is not set")

        run_id = uuid.uuid4().hex[:12]
        workspace = self.runs_root / run_id
        workspace.mkdir(parents=True, exist_ok=True)

        try:
            thought_provider = self.thought_provider_factory()
            verifier = self.verifier_provider_factory(objective=objective)
            engine = OmegaForgeEngine(
                session_id=run_id,
                objective=objective,
                workspace_dir=str(workspace),
                max_iterations=max_iterations,
            )
            executor = lambda thought: engine.dispatcher.execute_command(
                thought.proposed_action, cwd=str(workspace)
            )
            status = engine.run_until_complete(thought_provider, executor, verifier)
            result_obj = {
                "run_id": run_id,
                "status": status.value,
                "iterations": engine.state.current_iteration,
                "workspace": str(workspace),
            }
            return self._tool_success(msg_id, result_obj)
        except Exception as exc:
            return self._tool_error(msg_id, str(exc))

    def _call_query_memory(self, msg_id: Any, arguments: Dict[str, Any]) -> Dict[str, Any]:
        query = arguments.get("query")
        if not query or not isinstance(query, str):
            return self._tool_error(msg_id, "query is required")

        if self.memory is None:
            return self._tool_error(msg_id, "memory not configured")

        try:
            results = self.memory.search(query)
            return self._tool_success(msg_id, {"results": results})
        except Exception as exc:
            return self._tool_error(msg_id, str(exc))

    def _call_read_ledger(self, msg_id: Any, arguments: Dict[str, Any]) -> Dict[str, Any]:
        workspace = arguments.get("workspace")
        if not workspace or not isinstance(workspace, str):
            return self._tool_error(msg_id, "workspace is required")

        try:
            ledger_path = Path(workspace) / ".omega_ledger.json"
            if ledger_path.is_file():
                with open(ledger_path, "r", encoding="utf-8") as f:
                    entries = json.load(f)
                    if not isinstance(entries, list):
                        entries = []
            else:
                entries = []
            summary = summarize_ledger_entries(entries)
            return self._tool_success(msg_id, {"summary": summary, "entries": entries})
        except Exception as exc:
            return self._tool_error(msg_id, str(exc))

    @staticmethod
    def _tool_success(msg_id: Any, result_obj: Any) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(result_obj)}],
                "isError": False,
            },
        }

    @staticmethod
    def _tool_error(msg_id: Any, message: str) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps({"error": message})}],
                "isError": True,
            },
        }


# ============================================================================
# Transports
# ============================================================================

def serve_stdio(server: OmegaMCPServer) -> None:
    """Run JSON-RPC 2.0 loop over stdin/stdout."""
    for line in sys.stdin:
        line_str = line.strip()
        if not line_str:
            continue
        try:
            parsed = json.loads(line_str)
        except Exception:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            response = server.handle_message(parsed)

        if response is not None:
            sys.stdout.write(json.dumps(response, default=str) + "\n")
            sys.stdout.flush()


_sessions_lock = threading.Lock()
_sessions: dict[str, queue.Queue[str]] = {}


class _MCPHttpHandler(http.server.BaseHTTPRequestHandler):
    mcp_server: OmegaMCPServer | None = None
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        if parsed_url.path != "/sse":
            self._send_json(404, {"error": "not found"})
            return

        session_id = uuid.uuid4().hex
        q: queue.Queue[str] = queue.Queue()
        with _sessions_lock:
            _sessions[session_id] = q

        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()

            endpoint_msg = f"event: endpoint\ndata: /messages?sessionId={session_id}\n\n"
            self.wfile.write(endpoint_msg.encode("utf-8"))
            self.wfile.flush()

            while True:
                try:
                    data = q.get(timeout=20.0)
                    msg = f"event: message\ndata: {data}\n\n"
                    self.wfile.write(msg.encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            with _sessions_lock:
                _sessions.pop(session_id, None)

    def do_POST(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        if parsed_url.path != "/messages":
            self._send_json(404, {"error": "not found"})
            return

        query_params = urllib.parse.parse_qs(parsed_url.query)
        session_ids = query_params.get("sessionId", [])
        if not session_ids:
            self._send_json(404, {"error": "unknown session"})
            return

        session_id = session_ids[0]
        with _sessions_lock:
            q = _sessions.get(session_id)
        if q is None:
            self._send_json(404, {"error": "unknown session"})
            return

        content_length_header = self.headers.get("Content-Length")
        try:
            length = int(content_length_header) if content_length_header is not None else 0
            raw_body = self.rfile.read(length)
            msg = json.loads(raw_body.decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "invalid JSON"})
            return

        if self.mcp_server is not None:
            result = self.mcp_server.handle_message(msg)
            if result is not None:
                q.put(json.dumps(result, default=str))

        self.send_response(202)
        self.send_header("Content-Length", "0")
        self.end_headers()


def serve_http(server: OmegaMCPServer, host: str = "127.0.0.1", port: int = 8766) -> None:
    """Run MCP HTTP+SSE transport."""
    if host not in ("127.0.0.1", "localhost", "::1") and not os.environ.get("OMEGA_API_KEY"):
        raise ValueError("refusing to bind non-loopback without OMEGA_API_KEY")

    _MCPHttpHandler.mcp_server = server
    httpd = http.server.ThreadingHTTPServer((host, port), _MCPHttpHandler)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Omega MCP Server")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--workspace", default="omega_runs")
    parser.add_argument("--memory-file", default=None)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()

    server = OmegaMCPServer(runs_root=args.workspace, memory_file=args.memory_file)
    if args.transport == "stdio":
        serve_stdio(server)
    elif args.transport == "http":
        serve_http(server, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
