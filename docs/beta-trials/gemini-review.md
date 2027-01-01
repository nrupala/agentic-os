Here is the engineering plan addressing findings F1 through F5 from the beta trials. The core engine loop and its proven execution invariants remain untouched; all changes harden the perimeter contracts, packaging, and adapter surfaces.

---

### Finding F1 (Case 1): First-Class Release Verdict Artifact

* **Status:** ACCEPT.
* **Analysis:** Gate callers currently have to parse `.omega_state.json` and crawl `ledger.jsonl` to infer whether an iteration passed criteria or simply halted on an error limit. A Gate Agent requires an explicit, structured, machine-evaluable final verdict contract written directly to the run root.

#### 1. Proposed Change
* **Target Files:**
  * `omega/verdict.py` (new module)
  * `omega/engine.py` (callsite integration in run finalizer)
* **Contract Changes:**
  * Non-breaking additive change to engine completion.
  * Emits an artifact at `<run_dir>/verdict.json` upon engine halt or goal attainment.
  * Adds an optional CLI flag `--verdict-out <path>` (defaults to `<run_dir>/verdict.json`).
* **Verdict Schema (`verdict.json`):**
  ```json
  {
    "schema_version": "1.0.0",
    "status": "PASS",               // "PASS" | "FAIL" | "ABORTED"
    "run_id": "str",
    "target_commit": "str",
    "iterations_run": 3,
    "max_iterations": 10,
    "criteria_evaluations": [
      {
        "name": "test_suite_green",
        "passed": true,
        "evidence_ledger_idx": 14,
        "summary": "9/9 tests passed"
      },
      {
        "name": "security_check",
        "passed": true,
        "evidence_ledger_idx": 15,
        "summary": "eval() pattern eliminated from untrusted inputs"
      }
    ],
    "ledger_digest": "sha256:...",
    "stop_reason": "CRITERIA_SATISFIED" // "CRITERIA_SATISFIED" | "MAX_ITERATIONS" | "UNRECOVERABLE_ERROR"
  }
  ```

#### 2. Acceptance Check
1. Re-run Case 1 fixture (`omega run --dir fixtures/case1_rc`).
2. Assert `<run_dir>/verdict.json` is generated on disk.
3. Validate `verdict.json` against schema:
   - `status == "PASS"`.
   - `iterations_run == 3`.
   - Each entry in `criteria_evaluations` has a non-null `evidence_ledger_idx` mapping to an actual entry in `ledger.jsonl` containing the test harness output.
4. Intentionally inject an invalid test in iteration 3; verify `verdict.json` yields `status == "FAIL"` with `stop_reason == "MAX_ITERATIONS"` without raising an uncaught exception.

---

### Finding F2 (Case 3): Programmatic Provider Failure Taxonomy

* **Status:** ACCEPT.
* **Analysis:** A transport failure, HTTP 429/500, authentication failure, or provider timeout is fundamentally different from an LLM emitting malformed code or failing a unit test. Subsuming upstream infrastructure drops under generic provider entries prevents fleet supervisors from executing retry, fallback, or failover routing.

#### 1. Proposed Change
* **Target Files:**
  * `omega/errors.py` (new / updated error hierarchy)
  * `omega/providers/base.py`
  * `omega/providers/mcp.py` (and relevant stdio/http transports)
  * `omega/ledger.py`
* **Contract Changes:**
  * Ledger entry schema update for provider events: replaces free-text `"thought_provider"` errors with a typed `error_classification` object.
  * Backwards compatibility: Existing fields remain, `failure_class` is added to event payload.
* **Error Taxonomy (`omega.errors`):**
  ```python
  class OmegaProviderError(OmegaError): ...
  class ProviderTransportError(OmegaProviderError): ...     # Connection reset, stdio pipe closed, DNS failure
  class ProviderRateLimitError(OmegaProviderError): ...     # 429, quota exhausted
  class ProviderAuthError(OmegaProviderError): ...          # 401/403
  class ProviderMalformedResponse(OmegaProviderError): ...  # Garbage JSON, incomplete tool-call stream
  class ProviderTimeoutError(OmegaProviderError): ...        # Upstream wall-clock breach
  ```
* **Ledger Record Contract:**
  ```json
  {
    "type": "provider_call_failure",
    "provider_id": "mcp-stdio-local",
    "failure_class": "ProviderTransportError",
    "retryable": true,
    "http_status": null,
    "error_message": "Subprocess closed stdout unexpectedly (SIGPIPE)",
    "timestamp_utc": 1711928340.123
  }
  ```

#### 2. Acceptance Check
1. Re-run Case 3 stdio transport with SIGKILL injected into the mock MCP worker subprocess.
2. Read `ledger.jsonl`.
3. Assert that the record for the halt has:
   - `failure_class == "ProviderTransportError"`.
   - `retryable == true`.
4. Ensure fleet worker exit code is distinct: `EXIT_PROVIDER_OUTAGE (75)` vs `EXIT_TASK_FAILED (1)`.

---

### Finding F3 (Case 4): Non-Silent Email Front Door Objective Ingestion

* **Status:** ACCEPT.
* **Analysis:** Truncating multi-line input or relying solely on the subject line silently discards engineering briefs. If an adapter makes assumptions about where the objective lives, it must be completely explicit, and any dropped/ambiguous text must be rejected or signaled back to the sender before starting the engine.

#### 1. Proposed Change
* **Target Files:**
  * `omega/adapters/email_frontdoor.py`
* **Contract Changes:**
  * **Explicit Objective Directive:** Senders may explicitly bracket an objective with `-- OBJECTIVE -- ... -- END OBJECTIVE --`, or designate the Subject as canonical via `Subject: [TASK] <one-line task>`.
  * **Full Body Ingestion Mode:** If no explicit marker exists, the full sanitized plain-text body is accepted as the objective brief (replacing the legacy 1-line truncation).
  * **Rejection Reply Contract:** If the body exceeds maximum ingestion payload size (e.g., >64KB) or contains zero parseable instructions (empty body and generic subject), the front door sends an automated rejection reply immediately, without invoking the engine:
    ```text
    Subject: Re: [REJECTED] {Original Subject}
    Reason: Unparseable or ambiguous objective. Please provide an explicit brief
    either in the body or prefixed with '[TASK]' in the Subject.
    ```
* **Engine Ingestion Contract:**
  * Engine `run()` invocation receives `objective={"title": str, "description": str, "source": "email_adapter"}` instead of a flattened single-line string.

#### 2. Acceptance Check
1. Dispatch an email test fixture where Subject is `Bug Report` and the body contains a 500-word multi-step reproduction and verification plan.
2. Verify via engine debug log and ledger metadata that `run_params.objective.description` contains the complete 500-word text byte-for-byte.
3. Dispatch an empty body with Subject `Re: quick fix`.
4. Assert that no engine iteration launches, no `.omega_state.json` is modified, and a reply message is generated in the drop-folder containing the `[REJECTED]` subject prefix and descriptive rejection reason.

---

### Finding F4 (Case 5): Frozen Battery Discipline for Bench Exam Harness

* **Status:** ACCEPT.
* **Analysis:** Ad-hoc prompting produces drift, trivial samples, and skewed difficulty splits. A benchmark harness must treat the exam battery as immutable, versioned code with explicit distributions over domain types and difficulty bands.

#### 1. Proposed Change
* **Target Files:**
  * `omega/bench/battery.py` (new module)
  * `omega/bench/manifest.py`
  * `omega/bench/batteries/v1/` (static catalog)
* **Contract Changes:**
  * Eliminate dynamic run-time prompt generation of test cases for standard benchmark runs.
  * Introduce an explicit static battery schema with cryptographic digest verification:
    ```json
    {
      "battery_id": "omega-core-bench-v1",
      "manifest_hash": "sha256:...",
      "items": [
        {
          "id": "item_001",
          "category": "logic_synthesis",
          "difficulty_tier": "hard",
          "input": {...},
          "expected_digest": "sha256:...",
          "timeout_seconds": 30
        }
      ]
    }
    ```
  * Enforce diversity quotas in `battery.py`:
    * Maximum 25% single-step arithmetic / identity tasks.
    * At least 3 distinct domains: Algorithmic Synthesis, Multi-File Refactoring, Security Invariant Enforcement.
  * Add `--battery <path_or_version>` to CLI bench harness. Dynamic generation is pushed behind `--synthetic-adhoc` and disallowed in release gates.

#### 2. Acceptance Check
1. Execute `omega bench --battery v1`.
2. Verify harness asserts `manifest_hash` matches embedded integrity constant before starting iterations.
3. Validate that the 8-item suite executes with the frozen distribution:
   - 2 Algorithmic Synthesis (`tier: medium/hard`).
   - 3 Bug Isolation / Repair (`tier: medium`).
   - 2 Security Enforcement (`tier: hard`).
   - 1 Deterministic Parser Construction (`tier: easy`).
4. Re-run with a locally modified battery item file; verify the harness refuses to execute with an `IntegrityCheckError`.

---

### Finding F5 (Case 6): Kernel Packaging and Documentation Surface

* **Status:** ACCEPT.
* **Analysis:** The engine core is stdlib-only and clean, but missing standard packaging metadata (`pyproject.toml`) and up-to-date documentation. Licensees cannot install via `pip install .` or modern packaging standards (`uv`, `flit`, `poetry`), and the README misleads them into running legacy code.

#### 1. Proposed Change
* **Target Files:**
  * `pyproject.toml` (create)
  * `requirements.txt` (isolate/archive legacy requirements into `legacy/requirements-legacy.txt` or delete)
  * `README.md` (overhaul quickstart)
  * `omega/__init__.py` (version and clean kernel API export)
* **Contract Changes:**
  * Modern PEP 517/621 build spec using `flit_core.buildapi` or `setuptools`:
    ```toml
    [build-system]
    requires = ["setuptools>=61.0"]
    build-backend = "setuptools.build_meta"

    [project]
    name = "omegacode"
    version = "1.0.0"
    description = "Deterministic loop-closure software engine"
    readme = "README.md"
    requires-python = ">=3.10"
    dependencies = [] # stdlib only for the core kernel

    [project.optional-dependencies]
    mcp = ["mcp>=0.1.0"]
    dev = ["pytest>=7.0.0", "mypy>=1.0.0"]

    [project.scripts]
    omega = "omega.cli:main"
    ```
  * **README Overhaul:**
    * Strip all legacy `agentic-os.py` instructions from root docs.
    * Quick Start section now specifies:
      ```bash
      git clone git@github.com:nrupala/agentic-os.git
      cd agentic-os
      pip install .
      omega run --dir <target_repo> --objective "..."
      ```
    * Explicit architectural demarcation: Core Engine (zero external dependencies) vs. Adapters (optional dependencies).

#### 2. Acceptance Check
1. In a clean, isolated virtual environment (no site-packages):
   ```bash
   python -m venv test_env
   source test_env/bin/activate
   pip install --upgrade pip
   pip install .
   ```
2. Assert `pip install .` completes with 0 exit code and pulls 0 runtime wheels for the base install.
3. Run `which omega` and execute:
   ```bash
   omega --version
   ```
   Confirm output: `omegacode 1.0.0`.
4. Follow the updated README Quick Start verbatim; confirm test run completes without reference to `agentic-os.py`.
