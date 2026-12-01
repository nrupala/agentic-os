# agentic-OS: Unified Autonomous Agent System

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![GitHub stars](https://img.shields.io/github/stars/nrupala/agentic-OS)](https://github.com/nrupala/agentic-OS/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/nrupala/agentic-OS)](https://github.com/nrupala/agentic-OS/network)
[![GitHub issues](https://img.shields.io/github/issues/nrupala/agentic-OS)](https://github.com/nrupala/agentic-OS/issues)
[![GitHub pull requests](https://img.shields.io/github/issues-pr/nrupala/agentic-OS)](https://github.com/nrupala/agentic-OS/pulls)
[![CI](https://github.com/nrupala/agentic-OS/actions/workflows/ci.yml/badge.svg)](https://github.com/nrupala/agentic-OS/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/nrupala/agentic-OS/branch/main/graph/badge.svg)](https://codecov.io/gh/nrupala/agentic-OS)

**Version:** 2.0
**Date:** 2026-04-15

Paradise Stack + OMEGA-CODE = agentic-OS

**OMEGA-CODE: Autonomous Codebase Evolution System**

A production-ready, fully autonomous coding agent with cognitive abilities, self-correcting memory, and enterprise-grade security. The OMEGA-Executor is the primary entry point for all operations.

## OMEGA-CODE Manifest

See [OMEGA_CODE_MANIFEST.md](OMEGA_CODE_MANIFEST.md) for the full specification.

---

## Quick Start

```bash
# Run the subsystem smoke demo (encryption, handoff, RBAC, audit)
python agentic-os.py --demo

# Run with custom goal
python agentic-os.py --goal "Build a REST API with authentication"

# Run the REST API server
python agentic-os.py --serve
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      agentic-OS Core                        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐    │
│  │   Memory    │  │  Cognitive   │  │   Security     │    │
│  │   System    │  │   Engine     │  │   Layer        │    │
│  │  (3-tier)  │  │  (Meta+GAN)  │  │ (Vault+RBAC)  │    │
│  │             │  │              │  │                │    │
│  │ • SESSION   │  │ • Meta      │  │ • AES-256    │    │
│  │ • DAILY     │  │ • RAG       │  │ • RBAC       │    │
│  │ • LONG-TERM │  │ • GAN       │  │ • Audit      │    │
│  └─────────────┘  └──────────────┘  └────────────────┘    │
│                                                              │
│         ┌──────────────────────────────────────┐            │
│         │         Recursive Forge Loop          │            │
│         │                                       │            │
│         │   1. RECOLLECT (Load state)          │            │
│         │   2. THINK (Cognitive processing)     │            │
│         │   3. GENERATE (GAN code gen)         │            │
│         │   4. VERIFY (Sandbox check)          │            │
│         │   5. PERSIST (Save + remember)        │            │
│         │   6. EVALUATE (Self-assessment)      │            │
│         └──────────────────────────────────────┘            │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 19-Phase OMEGA-CODE Integration

| Phase | Component | File | Status |
|-------|-----------|------|--------|
| 1 | Genesis & Foundation | omega_genesis.sh | OK |
| 2 | Meta-Cognition Engine | omega_meta_logic.py | OK |
| 3 | Discipline Protocol | omega_forge.py | OK |
| 4 | Never-Quit Orchestrator | omega_engine.sh | OK |
| 5 | Temporal State Engine | StateSnapshot | OK |
| 6 | Self-Developing Intelligence | omega_self_develop.py | OK |
| 7 | Hierarchical Memory | omega_hierarchical_memory.py | OK |
| 8 | Vacuum Protocol | omega_vacuum.py | OK |
| 9 | Systemd Guardian | omega-guardian.service | NOT IN REPO |
| 10 | Docker Hardening | docker/Dockerfile.omega | OK |
| 11 | Docker Compose | docker-compose.yml | OK |
| 12 | Self-Evaluation | omega_self_eval.py | OK |
| 13 | RAG + GAN | omega_rag.py, omega_gan.py | OK |
| 14 | Zero-Trust Security | omega_vault.py | OK |
| 15 | RBAC Access | omega_access.py | OK |
| 16 | Audit Trail | omega_audit.py | OK |
| 17 | Observability | Loki + Grafana | NOT IN REPO (external stack; observability/ holds circuit breaker, health, metrics, tracing modules) |
| 18 | Alerting | omega_mail.py | OK |
| 19 | System Recovery | omega_iso_gen.sh | MISSING (no ISO build tooling exists in this repo) |

---

## Subsystems

### Memory System (3-Tier)
```
┌─────────────────────────────────────────┐
│  LONG-TERM (MEMORY.md)                  │
│  Distilled wisdom, persists forever      │
├─────────────────────────────────────────┤
│  MEDIUM-TERM (Daily logs)               │
│  Episodic memory, 7-day retention        │
├─────────────────────────────────────────┤
│  SHORT-TERM (SESSION-STATE.md)          │
│  Active context, wiped on session end   │
└─────────────────────────────────────────┘
```

### Cognitive Engine
- **Meta-Cognition**: Failure pattern analysis, constraint derivation
- **RAG**: Semantic retrieval from long-term memory
- **GAN**: Generator creates code, Discriminator evaluates quality

### Security Layer
- **AES-256-GCM**: At-rest encryption of phase outputs and handoffs (`engine/omega_phase_encryptor.py`, `engine/zero_knowledge_handoff.py`). The key comes from the `OMEGA_ENCRYPTION_KEY` environment variable (base64-encoded 32-byte key), or a pre-existing legacy key file written by older versions. No key is hard-coded or auto-generated: with no key configured, encryption calls raise instead of writing plaintext (fail-closed).
- **RBAC**: Role-based access (ADMIN, DEVELOPER, AUDITOR) in `security/omega_access.py`, enforced on the API server's protected endpoints (`/api/v1/execute`, `/api/v1/validate/{execution_id}`, `/api/v1/status/{execution_id}`, `/api/v1/results/{execution_id}`, `/api/v1/executions`). API keys are configured per role via `AGENTIC_OS_ADMIN_API_KEYS`, `AGENTIC_OS_API_KEYS` and `AGENTIC_OS_AUDITOR_API_KEYS`; an HS256 JWT signed with `JWT_SECRET` is also accepted. Missing or invalid credentials are rejected with HTTP 401, insufficient role with HTTP 403.
- **Audit Trail**: Tamper-evident JSONL logging in `security/omega_audit.py` — an append-only, SHA-256 hash-chained log (path from `OMEGA_AUDIT_LOG`, default `.omega/audit.jsonl`) written by the API execute and validate paths, verifiable with `verify_chain()`.

### Observability
- **Loki**: Log aggregation
- **Grafana**: Visualization dashboards
- **Self-Evaluation**: Periodic cognitive reports

---

## Usage

### Python API

There is no `AgenticOS` class in this repository (`agentic_os/__init__.py`
is empty). The supported programmatic surface is the REST API served by
`api/server.py`; every protected endpoint needs an `X-API-Key` header
carrying a configured key (see Security Layer):

```python
import requests

API = "http://localhost:8080"
HEADERS = {"X-API-Key": "your-configured-key"}

# Execute a goal
response = requests.post(
    f"{API}/api/v1/execute",
    json={"goal": "Build a REST API", "request_type": "api"},
    headers=HEADERS,
)
execution_id = response.json()["execution_id"]

# Check status
status = requests.get(f"{API}/api/v1/status/{execution_id}", headers=HEADERS)
print(status.json())
```

### CLI

```bash
# Demo mode
python agentic-os.py --demo

# Custom goal
python agentic-os.py --goal "Create a user authentication system"

# With max iterations
python agentic-os.py --goal "Build a chatbot" --max 100
```

### Docker

```bash
# Full stack (compose file lives at the repository root)
docker-compose up --build

# Or build the hardened OMEGA image on its own
docker build -f docker/Dockerfile.omega -t agentic-os-omega .

# Access services
# Grafana: http://localhost:3000 (omega/omega-secure-123)
# Loki: http://localhost:3100
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| PROJECT_NAME | default | Project identifier |
| GOAL | - | Task goal |
| MAX_ATTEMPTS | 50 | Max iterations |
| LLM_PROVIDER | lmstudio | LLM provider |
| LLM_API_KEY | - | API key |
| OMEGA_ENCRYPTION_KEY | - | Base64-encoded 32-byte AES-256 key for phase encryption (fail-closed when unset) |
| AGENTIC_OS_ADMIN_API_KEYS | - | Comma-separated ADMIN API keys for the REST API |
| AGENTIC_OS_API_KEYS | - | Comma-separated DEVELOPER API keys for the REST API |
| AGENTIC_OS_AUDITOR_API_KEYS | - | Comma-separated AUDITOR API keys for the REST API |
| JWT_SECRET | - | When set, HS256 JWTs signed with it are accepted by the REST API |
| OMEGA_AUDIT_LOG | .omega/audit.jsonl | Path of the tamper-evident audit log |

---

## File Structure

```
agentic-OS/
├── agentic-os.py              # Unified entry point (--goal / --serve / --demo)
├── quickstart.py             # Subsystem smoke demo
├── omega_genesis.sh          # Checkout setup (phase 1)
├── omega_engine.sh           # API server supervisor loop (phase 4)
├── integration_test.py       # Runs the repo test suite
│
├── engine/
│   ├── omega_forge.py        # Core recursive engine
│   ├── omega_meta_logic.py   # Meta-cognition
│   ├── omega_gan.py          # GAN self-correction
│   ├── omega_rag.py          # RAG retrieval
│   ├── omega_hierarchical_memory.py  # 3-tier memory
│   ├── omega_self_eval.py    # Self-evaluation
│   ├── omega_vacuum.py       # Log cleanup
│   └── omega_integrator.py   # Integration hub
│
├── docker/
│   └── Dockerfile.omega       # Hardened container
│
├── security/
│   ├── omega_vault.py       # Encrypted secret store (AES-256-GCM)
│   ├── omega_access.py       # RBAC
│   ├── omega_audit.py        # Tamper-evident audit trail
│   ├── omega_mail.py         # Email alerts
│   └── secrets.py            # Environment-based secrets helpers
│
└── observability/             # Circuit breaker, health, metrics, tracing
                               # (Loki/Grafana configs are not in this repo)
```

---

## How It Works

### Recursive Loop

```
1. RECOLLECT
   └── Load previous state from SQLite
   └── Check memory for context

2. THINK
   └── RAG retrieves relevant memories
   └── Meta-cognition analyzes patterns
   └── Generate disciplined prompt

3. GENERATE
   └── GAN generates code solution
   └── Discriminator evaluates quality
   └── Loop until passed or max iterations

4. VERIFY
   └── Execute in sandbox (Docker)
   └── Check for errors
   └── Return to THINK if failed

5. PERSIST
   └── Save state to SQLite
   └── Update memory (WAL protocol)
   └── Commit to Git

6. EVALUATE
   └── Self-assessment report
   └── Distill lessons
   └── Send alerts if needed
```

### Self-Correction

```
┌─────────────┐     Generate      ┌─────────────┐
│  Generator  │ ─────────────────>│ Discriminator│
│             │                  │             │
│ Creates     │                  │ Evaluates    │
│ code        │                  │ quality      │
└─────────────┘                  └──────┬──────┘
       ▲                               │
       │       Refine                   │ Score
       └───────────────────────────────┘
              < 0.7?
```

---

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Quick Start

```bash
# Fork and clone
git clone https://github.com/YOUR_USERNAME/agentic-OS.git
cd agentic-OS

# Create feature branch
git checkout -b feature/amazing-feature

# Make changes and test
python -m pytest tests/

# Commit and push
git commit -m "feat: add amazing feature"
git push origin feature/amazing-feature

# Open PR
gh pr create --fill
```

---

## GitHub Resources

| Resource | Link |
|----------|------|
| Repository | https://github.com/nrupala/agentic-OS |
| Issues | https://github.com/nrupala/agentic-OS/issues |
| Discussions | https://github.com/nrupala/agentic-OS/discussions |
| Actions | https://github.com/nrupala/agentic-OS/actions |
| Security | https://github.com/nrupala/agentic-OS/security |

---

## Referenced Projects

This project is built upon the following open-source research:

| Project | Stars | Description |
|--------|-------|-------------|
| [opencode](https://github.com/opencode-ai/opencode) | 142K | Open source coding agent |
| [AutoGPT](https://github.com/Significant-Gravitas/AutoGPT) | 183K | Autonomous agent platform |
| [Paradise Stack](https://github.com/mustbeperfect/definitive-opensource) | 3.2K | Agent development framework |
| [OMEGA-CODE](https://github.com/sh栖息桧/omega-code) | - | Recursive autonomous agent |

---

## Status

**Phase status (honest, per the table above):** phases 1–8, 10–16 and 18
have their named artifacts in this repo. Phase 9 (omega-guardian.service)
and phase 17 (Loki + Grafana configs) are NOT IN REPO, and phase 19
(omega_iso_gen.sh) is MISSING — no ISO build tooling exists here.

Run `python integration_test.py` to verify all subsystems (it runs the
repo's pytest suite: tests/, agentic_os/omega/tests/, omegacode/tests/).

---

## License

Copyright © 2026 2351485 ALBERTA INC.

This project is licensed under the **GNU Affero General Public License v3.0** (`AGPL-3.0-only`). See the [`LICENSE`](LICENSE) file for the full license text.

### Commercial Licensing

Commercial use, proprietary integration, or distribution that departs from the terms of the AGPL-3.0 is available strictly through a separate written commercial agreement with **2351485 ALBERTA INC.** Refer to [`LICENSE-COMMERCIAL.md`](LICENSE-COMMERCIAL.md) for details, or direct inquiries to `info@aimlds.org`.

---

*Last Updated: 2026-04-15*
