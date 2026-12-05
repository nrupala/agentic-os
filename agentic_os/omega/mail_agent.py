# Copyright © 2026 2351485 ALBERTA INC.
# SPDX-License-Identifier: AGPL-3.0-only

import argparse
from dataclasses import dataclass
import imaplib
import email.parser
import email.policy
import email.utils
from email.message import EmailMessage
import json
import os
from pathlib import Path
import smtplib
import ssl
import sys
import time
from typing import Any, Callable, Iterable, Optional
import uuid

from agentic_os.omega.core.engine import OmegaForgeEngine
from agentic_os.omega.core.ledger_summary import format_ledger_markdown, summarize_ledger_entries
from agentic_os.omega.core.llm_provider import create_thought_provider
from agentic_os.omega.core.llm_verifier import create_verifier_provider
from agentic_os.omega.core.state import StepStatus


@dataclass
class ParsedMail:
    sender: str
    subject: str
    objective: str
    message_id: Optional[str]


def parse_mail(raw: bytes) -> ParsedMail:
    msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(raw)

    raw_from = msg.get("From", "")
    _, sender_addr = email.utils.parseaddr(str(raw_from))
    sender = sender_addr.strip().lower()

    raw_subject = msg.get("Subject")
    subject = str(raw_subject) if raw_subject is not None else ""

    clean_obj = subject.strip()
    while clean_obj.lower().startswith("re:"):
        clean_obj = clean_obj[3:].strip()

    if clean_obj:
        objective = clean_obj
    else:
        body_part = msg.get_body(("plain",)) if msg.is_multipart() else msg
        body_text = ""
        if body_part is not None:
            try:
                content = body_part.get_content()
                if isinstance(content, str):
                    body_text = content
            except Exception:
                payload = body_part.get_payload(decode=True)
                if isinstance(payload, bytes):
                    body_text = payload.decode("utf-8", errors="replace")
                elif isinstance(payload, str):
                    body_text = payload

        objective = ""
        for line in body_text.splitlines():
            stripped = line.strip()
            if stripped:
                objective = stripped
                break

    raw_id = msg.get("Message-ID")
    message_id = str(raw_id) if raw_id is not None else None

    return ParsedMail(
        sender=sender,
        subject=subject,
        objective=objective,
        message_id=message_id,
    )


class MailAgent:
    def __init__(
        self,
        runs_root="omega_runs",
        allowlist=None,
        thought_provider_factory=create_thought_provider,
        verifier_provider_factory=create_verifier_provider,
        max_iterations=10,
    ):
        self.runs_root = Path(runs_root)
        if allowlist is None:
            raw_allowlist = os.environ.get("OMEGA_MAIL_ALLOWLIST", "").split(",")
        elif isinstance(allowlist, str):
            raw_allowlist = allowlist.split(",")
        else:
            raw_allowlist = allowlist

        self.allowlist = {
            addr.strip().lower() for addr in raw_allowlist if addr and addr.strip()
        }
        self.thought_provider_factory = thought_provider_factory
        self.verifier_provider_factory = verifier_provider_factory
        self._custom_factories = (
            thought_provider_factory is not create_thought_provider
        ) or (verifier_provider_factory is not create_verifier_provider)
        self.max_iterations = max_iterations

    def process_message(self, raw: bytes) -> dict:
        parsed = parse_mail(raw)

        sender_key = (parsed.sender or "").strip().lower()
        if sender_key not in self.allowlist:
            return {
                "status": "rejected",
                "reason": "sender not authorized",
                "sender": parsed.sender,
                "reply": None,
                "run_id": None,
            }

        if not parsed.objective:
            body = (
                "Your message carried no objective: the subject was empty and no "
                "usable body line was found. Send an email whose subject is the "
                "objective you want executed."
            )
            reply = self._compose_reply(parsed, body)
            return {
                "status": "rejected",
                "reason": "empty objective",
                "sender": parsed.sender,
                "reply": reply,
                "run_id": None,
            }

        if not self._custom_factories and not os.environ.get("GEMINI_API_KEY"):
            body = (
                "The Omegacode engine is not configured on this host "
                "(GEMINI_API_KEY is not set), so your objective could not be run."
            )
            reply = self._compose_reply(parsed, body)
            return {
                "status": "failed",
                "reason": "GEMINI_API_KEY is not set",
                "sender": parsed.sender,
                "reply": reply,
                "run_id": None,
            }

        run_id = uuid.uuid4().hex[:12]
        workspace = self.runs_root / run_id
        workspace.mkdir(parents=True, exist_ok=True)

        engine = None
        try:
            thought_provider = self.thought_provider_factory()
            verifier = self.verifier_provider_factory(objective=parsed.objective)
            engine = OmegaForgeEngine(
                session_id=run_id,
                objective=parsed.objective,
                workspace_dir=workspace,
                max_iterations=self.max_iterations,
            )
            executor = lambda thought: engine.dispatcher.execute_command(
                thought.proposed_action, cwd=workspace
            )
            status = engine.run_until_complete(thought_provider, executor, verifier)
            iterations = engine.state.current_iteration
            detail = None
        except Exception as exc:
            status = StepStatus.FAIL
            iterations = engine.state.current_iteration if engine is not None else 0
            detail = str(exc)

        ledger_file = workspace / ".omega_ledger.json"
        entries = []
        if ledger_file.is_file():
            try:
                entries = json.loads(ledger_file.read_text(encoding="utf-8"))
            except Exception:
                entries = []

        body_lines = [
            f"Objective: {parsed.objective}",
            f"Status: {status.value}",
            f"Iterations: {iterations}",
            f"Run: {run_id}",
        ]
        if detail:
            body_lines.append(f"Detail: {detail}")
        body_lines.extend(
            [
                "",
                "Ledger summary:",
                format_ledger_markdown(summarize_ledger_entries(entries)),
            ]
        )
        body = "\n".join(body_lines)

        reply = self._compose_reply(parsed, body, workspace=workspace)
        return {
            "status": "completed" if status == StepStatus.PASS else "failed",
            "reason": detail,
            "sender": parsed.sender,
            "reply": reply,
            "run_id": run_id,
            "iterations": iterations,
            "engine_status": status.value,
        }

    def _compose_reply(self, parsed, body_text: str, workspace=None) -> bytes:
        msg = EmailMessage()
        msg["From"] = "omegacode@localhost"
        msg["To"] = parsed.sender
        msg["Subject"] = "Re: " + (parsed.subject if parsed.subject else "(no subject)")
        if parsed.message_id:
            msg["In-Reply-To"] = parsed.message_id
            msg["References"] = parsed.message_id
        msg.set_content(body_text)

        if workspace is not None:
            for name in (".omega_state.json", ".omega_ledger.json"):
                fpath = Path(workspace) / name
                if fpath.is_file():
                    msg.add_attachment(
                        fpath.read_bytes(),
                        maintype="application",
                        subtype="json",
                        filename=name,
                    )

        return msg.as_bytes()


def process_inbox_dir(agent: MailAgent, inbox_dir, outbox_dir) -> list[dict]:
    inbox = Path(inbox_dir)
    outbox = Path(outbox_dir)
    outbox.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    for path in sorted(inbox.glob("*.eml")):
        raw = path.read_bytes()
        result = agent.process_message(raw)
        if result["reply"] is not None:
            reply_path = outbox / (path.stem + ".reply.eml")
            reply_path.write_bytes(result["reply"])
        path.rename(path.with_suffix(".done"))
        results.append(result)
    return results


def send_reply_smtp(
    reply: bytes,
    *,
    host: str,
    port: int = 587,
    username: str | None = None,
    password: str | None = None,
    use_tls: bool = True,
) -> None:
    msg = BytesParser(policy=default).parsebytes(reply)
    server = smtplib.SMTP(host, port, timeout=30)
    try:
        if use_tls:
            server.starttls(context=ssl.create_default_context())
        if username:
            server.login(username, password or "")
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass


def poll_imap_once(
    agent: MailAgent,
    *,
    host: str,
    username: str,
    password: str,
    mailbox: str = "INBOX",
    smtp: dict | None = None,
) -> list[dict]:
    imap = imaplib.IMAP4_SSL(host)
    results: list[dict] = []
    try:
        imap.login(username, password)
        imap.select(mailbox)
        typ, data = imap.search(None, "UNSEEN")
        if typ == "OK" and data and data[0]:
            msg_nums = data[0].split()
            for num in msg_nums:
                fetch_typ, msg_data = imap.fetch(num, "(RFC822)")
                if fetch_typ != "OK" or not msg_data:
                    continue
                raw_bytes = b""
                for part in msg_data:
                    if isinstance(part, tuple) and len(part) >= 2:
                        raw_bytes = part[1]
                        break
                result = agent.process_message(raw_bytes)
                if result["reply"] is not None and smtp is not None:
                    send_reply_smtp(result["reply"], **smtp)
                if result["status"] in ("completed", "failed"):
                    imap.store(num, "+FLAGS", "\\Seen")
                results.append(result)
    finally:
        try:
            imap.logout()
        except Exception:
            pass
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Omega Mail Agent")
    parser.add_argument("--inbox", type=str, default=None, help="Directory mode inbox path")
    parser.add_argument("--outbox", type=str, default="omega_outbox", help="Directory mode outbox path")
    parser.add_argument("--workspace", type=str, default="omega_runs", help="Runs root workspace directory")
    parser.add_argument("--watch", type=int, default=0, help="Seconds between passes (0 = single pass)")
    parser.add_argument("--max-iterations", type=int, default=10, help="Max iterations per task run")
    args = parser.parse_args()

    if not args.inbox:
        print("Error: directory mode requires --inbox", file=sys.stderr)
        return 2

    agent = MailAgent(runs_root=args.workspace, max_iterations=args.max_iterations)

    while True:
        results = process_inbox_dir(agent, args.inbox, args.outbox)
        for result in results:
            print(f"{result['status']}: {result.get('run_id') or result.get('reason') or ''}")
        if not args.watch:
            break
        time.sleep(args.watch)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
