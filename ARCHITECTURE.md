# ARCHITECTURE.md — TaskForge Technical Specification

**System:** TaskForge (Track 1: Coding Task Factory)  
**Standard:** Harbor Task Specification v1.4 / Terminal-Bench 2.0  
**Status:** Foundational Architecture & Phase 1 Specification

---

## 1. System Overview & Proposed Brand Identities

TaskForge is an automated, deterministic-first task generation engine designed to ingest any git software repository and transform its codebase into reproducible, rigorously validated feature-development tasks compliant with Harbor.

### Brand Identity Candidates
1. **TaskForge** *(Current working title)*: Evokes an industrial, heavy-duty factory forging standardized, resilient evaluation packages.
2. **SeamForge**: Emphasizes our AST "Frontier Seam" synthesis technique—locating natural extension points and architectural seams across codebases.
3. **RedGold Engine**: Highlights the Fail-to-Pass verification lifecycle where tests begin strictly red (`TEST_RED`) and transition to gold (`GOLD_GREEN`), proven under mutation stress (`MUTANT_RED`).
4. **HarborCraft**: Focuses on native Harbor craftsmanship and 100% interoperability with Terminal-Bench evaluation standards.

---

## 2. High-Level System Architecture

TaskForge couples a deterministic static analysis pipeline with a strictly constrained synthesis layer and a state-machine verification engine.

```mermaid
flowchart TD
    subgraph INGESTION["1. Repository Ingestion & Discovery"]
        Repo["Source Repository (Git / Local)"]
        TrackA["Track A: Git-Time-Travel Miner\n(git log + AST diffs)"]
        TrackB["Track B: AST Frontier Seam Synthesizer\n(Call graphs + Route/Interface registries)"]
        Fingerprinter["Polyglot Environment Fingerprinter\n(Lockfiles & Build Manifests)"]
        
        Repo --> TrackA
        Repo --> TrackB
        Repo --> Fingerprinter
    end

    subgraph DISCOVERY_AGGREGATION["2. Task Candidate Scaffolding"]
        Candidate["Candidate Task Model\n- Base Commit\n- Target Commit / Seam\n- Source Diff\n- Test Diff\n- Environment Spec"]
        TrackA --> Candidate
        TrackB --> Candidate
        Fingerprinter --> Candidate
    end

    subgraph AI_SYNTHESIS["3. Constrained AI Layer (ai/)"]
        ContextBuilder["ai/context_builder.py\n(AST Slices, Signatures & Call Trees ONLY)"]
        PromptTemplates["ai/prompts/*.jinja\n(Negative Grounding & Temp 0.1)"]
        LLM["Language Model Engine\n(Pydantic v2 JSON Schema Enforcement)"]
        InstructionGen["instruction.md Draft"]
        TestSynthesis["test_patch Synthesis (Track B)"]

        Candidate --> ContextBuilder
        ContextBuilder --> LLM
        PromptTemplates --> LLM
        LLM --> InstructionGen
        LLM --> TestSynthesis
    end

    subgraph VERIFIER_ENGINE["4. LangGraph 4-Gate Verifier"]
        Gate1["Gate 1: BASE_GREEN\n(Base commit tests 100% pass)"]
        Gate2["Gate 2: TEST_RED\n(New feature tests fail on base)"]
        Gate3["Gate 3: GOLD_GREEN\n(Reference patch passes all tests in Harbor)"]
        Gate4["Gate 4: MUTANT_RED\n(AST Mutants killed >= 80%)"]
        AmbiguityCheck["Deterministic Ambiguity Linter\n(AST Symbols vs instruction.md)"]
        HITL["Optional HITL Review Gate"]

        Candidate --> Gate1
        InstructionGen --> AmbiguityCheck
        TestSynthesis --> Gate2
        Gate1 --> Gate2
        Gate2 --> Gate3
        Gate3 --> Gate4
        Gate4 --> AmbiguityCheck
        AmbiguityCheck --> HITL
    end

    subgraph EXPORT["5. Harbor Task Package Export"]
        ExportDir["Harbor Task Package\n- instruction.md\n- task.toml (v1.4)\n- environment/Dockerfile\n- solution/solve.sh\n- tests/test.sh\n- validation_evidence.json"]
        HarborLint["Harbor CLI Validation\n(harbor lint --select ALL)"]
        HarborRun["Harbor Oracle Evaluation\n(harbor run --agent oracle)"]

        HITL --> ExportDir
        ExportDir --> HarborLint
        HarborLint --> HarborRun
    end

    subgraph TELEMETRY["6. Telemetry & Console (FastAPI + React 19)"]
        FastAPIServer["FastAPI REST & WebSocket Hub"]
        ReactUI["React 19 Telemetry Console\n(Seam Graph, 4-Gate Visualizer, Mutant Matrix, Diff Viewer)"]
        DemoSeed["seed_demo.py / Offline Replay Engine"]

        VERIFIER_ENGINE -.-> FastAPIServer
        EXPORT -.-> FastAPIServer
        DemoSeed --> FastAPIServer
        FastAPIServer <--> ReactUI
    end
```

---

## 3. Core Component Specifications

### 3.1 Module 1: Hybrid Task Discovery Engine (100% Deterministic)

The Discovery Engine identifies task candidates through two orthogonal pathways:

#### Track A: Git-Time-Travel Miner
- **Target:** Repositories with rich commit histories.
- **Selection Heuristics:**
  - Commit touch radius: $2 \leq N_{\text{files}} \leq 6$.
  - File composition: At least one implementation file and at least one test file modified simultaneously.
  - Exclude merge commits, pure documentation updates (`.md`, `.rst`), formatting commits, and CI/CD-only changes.
- **Tree-sitter AST Diff Analysis:**
  - Parse `parent_commit` and `commit` ASTs across modified files.
  - Extract added functions, modified class signatures, new method declarations, and added test cases.
  - Classify commit as `feature_addition` vs `bug_fix` vs `refactor` based on AST node delta ratios.
- **Patch Extraction:**
  - `base_commit` = `commit~1` (parent commit).
  - `reference_patch` = Diff of implementation files (`git diff parent commit -- src/`).
  - `test_patch` = Diff of test files (`git diff parent commit -- tests/`).

#### Track B: AST "Frontier Seam" Synthesizer
- **Target:** Shallow-history repos, monorepos with squashed history, or brand-new codebases.
- **Discovery Mechanics:**
  1. **Abstract Interface & ABC Inspection:** Locates abstract classes (`abc.ABC`, interfaces, protocol classes) with unimplemented or partially implemented abstract methods.
  2. **Router & Endpoint Inspection:** Parses route decorators (e.g., `@app.get`, `@router.post`, Express routers) to detect stubbed endpoints (returning `501 Not Implemented`, `TODO`, or default placeholders).
  3. **Call Graph Leaf Identification:** Builds module dependency graphs and finds peripheral business logic functions with high inward dependency but low branching complexity.
- **Output:** Emits a candidate "Frontier Seam" descriptor containing the target file, target class/function, parameter signatures, and existing caller context.

---

### 3.2 Module 2: Polyglot Environment Fingerprinter

Deterministic inspection of repository manifests to emit Harbor-compliant container definitions (`environment/Dockerfile` and `task.toml`).

| Language / Framework | Manifests Inspected | Lockfiles | Base Image Strategy | Test Runner Auto-Config |
| :--- | :--- | :--- | :--- | :--- |
| **Python** | `pyproject.toml`, `setup.cfg`, `requirements.txt` | `poetry.lock`, `Pipfile.lock`, `uv.lock` | `python:3.11-slim-bookworm` | `pytest -v --tb=short` |
| **Node.js / TS** | `package.json`, `tsconfig.json` | `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock` | `node:20-bookworm-slim` | `npm test` / `pnpm test` |
| **Rust** | `Cargo.toml` | `Cargo.lock` | `rust:1.76-slim-bookworm` | `cargo test` |
| **Go** | `go.mod` | `go.sum` | `golang:1.22-bookworm` | `go test -v ./...` |
| **Pre-existing Container** | `Dockerfile`, `docker-compose.yml` | N/A | Preserves repo base image | Auto-detects entrypoint |

**Deterministic Rules:**
1. Pin images to specific patch or debian version tags (no `latest`).
2. Generate an unprivileged `agent` user (UID 1000) for running agent commands.
3. Pre-install dependencies during `docker build` so offline evaluation has 0 network latency.

---

### 3.3 Module 3: Constrained, Externalized AI Layer (`ai/`)

The LLM is strictly isolated behind `backend/app/ai/context_builder.py`.

#### Strict Context Boundary
The LLM never receives a raw repository dump. `context_builder.py` produces a compressed JSON payload containing:
```json
{
  "task_type": "git_time_travel",
  "base_commit": "a1b2c3d4",
  "affected_files": ["app/routers/auth.py", "app/services/token.py"],
  "ast_diff": {
    "added_symbols": ["TokenRevocationService", "revoke_token", "is_revoked"],
    "modified_signatures": ["verify_token(token: str, check_revoked: bool = True) -> TokenPayload"]
  },
  "asserted_tests": [
    "test_revoked_token_raises_401",
    "test_valid_token_succeeds"
  ],
  "existing_helpers": ["get_db", "create_access_token", "InvalidTokenException"]
}
```

#### Prompt Configuration
- Templates stored in `backend/app/ai/prompts/*.jinja`.
- Sampling parameters: `temperature=0.1`, `top_p=0.95`.
- Schema enforcement: Pydantic v2 structured schemas (`expect_json=True`).
- **Negative Grounding Rule:**
  - "You must only reference existing modules and dependencies listed in the context."
  - "Do not invent new top-level libraries."
  - "Every error code, exception name, and parameter must match the asserted tests exactly."

---

### 3.4 Module 4: The 4-Gate Fail-to-Pass + Mutation Verifier (LangGraph State Machine)

The verifier orchestrates execution across 4 deterministic gates using a LangGraph state machine.

```mermaid
stateDiagram-v2
    [*] --> BASE_GREEN_GATE: Initiate Verification

    state BASE_GREEN_GATE {
        [*] --> RunBaseTests
        RunBaseTests --> CheckBasePass
    }
    CheckBasePass --> TEST_RED_GATE: 100% Pass (No Regression)
    CheckBasePass --> REJECTED_BASE_BROKEN: Any Failure

    state TEST_RED_GATE {
        [*] --> ApplyTestPatch
        ApplyTestPatch --> RunNewFeatureTests
        RunNewFeatureTests --> CheckTestFails
    }
    CheckTestFails --> GOLD_GREEN_GATE: Feature Tests Fail as Expected (Red)
    CheckTestFails --> REJECTED_VACUOUS_TESTS: Tests Pass Without Solution

    state GOLD_GREEN_GATE {
        [*] --> ApplyReferencePatch
        ApplyReferencePatch --> RunAllTestsInHarbor
        RunAllTestsInHarbor --> CheckRewardOutput
    }
    CheckRewardOutput --> MUTANT_RED_GATE: All Tests Pass (Reward = 1)
    CheckRewardOutput --> REJECTED_SOLUTION_BROKEN: Reward != 1 or Tests Fail

    state MUTANT_RED_GATE {
        [*] --> InjectMutants
        InjectMutants --> RunMutantTrials
        RunMutantTrials --> CalculateKillRate
    }
    CalculateKillRate --> AMBIGUITY_LINTER: Kill Rate >= 80% (Mutants Killed)
    CalculateKillRate --> REJECTED_WEAK_TESTS: Kill Rate < 80%

    state AMBIGUITY_LINTER {
        [*] --> ExtractAssertedSymbols
        ExtractAssertedSymbols --> CrossCheckInstruction
        CrossCheckInstruction --> VerifySymbolCoverage
    }
    VerifySymbolCoverage --> HITL_APPROVAL_GATE: 100% Symbol Coverage
    VerifySymbolCoverage --> AUTO_PATCH_INSTRUCTION: Coverage Gaps Found
    AUTO_PATCH_INSTRUCTION --> VerifySymbolCoverage

    state HITL_APPROVAL_GATE {
        [*] --> PresentCandidate
        PresentCandidate --> AwaitDecision
    }
    AwaitDecision --> EXPORT_HARBOR_PACKAGE: Approved / Auto-Approved
    AwaitDecision --> REJECTED_USER_DISCARD: Discarded

    EXPORT_HARBOR_PACKAGE --> [*]
    REJECTED_BASE_BROKEN --> [*]
    REJECTED_VACUOUS_TESTS --> [*]
    REJECTED_SOLUTION_BROKEN --> [*]
    REJECTED_WEAK_TESTS --> [*]
    REJECTED_USER_DISCARD --> [*]
```

#### Mutation Engine Mechanics
- Ingests `reference_patch`.
- Parses modified functions into Tree-sitter AST nodes.
- Injects 3–5 synthetic mutations:
  1. **Binary Operator Inversion:** `==` $\to$ `!=`, `<` $\to$ `>=`, `and` $\to$ `or`.
  2. **Boundary Value Alteration:** `0` $\to$ `1`, `n` $\to$ `n + 1`, `""` $\to$ `"mutant"`.
  3. **Return Value Elimination:** `return x` $\to$ `return None` or `return {}`.
  4. **Statement Block Deletion:** Remove body of conditional branch.
- Runs `tests/test.sh` against each mutant. If $\geq 80\%$ of mutants fail the test suite, the task passes the mutation gate.

---

### 3.5 Module 5: Deterministic Ambiguity Linter

The Ambiguity Linter guarantees that agents receiving `instruction.md` are not penalized for underspecified requirements:
1. **Symbol Extraction:** Parses `tests/test_outputs.py` (and test fixtures) to collect:
   - Imported classes, functions, and models.
   - Asserted status codes (e.g., `401`, `404`, `422`).
   - Raised exception types (e.g., `TokenRevokedError`, `ValueError`).
   - Boundary constants (e.g., `max_retries=3`, `timeout=30`).
2. **Instruction Cross-Checking:** Performs exact and normalized substring matching against `instruction.md`.
3. **Scoring & Patching:**
   - Ambiguity Score: $S_{\text{ambiguity}} = \frac{N_{\text{matched}}}{N_{\text{total}}}$.
   - If $S_{\text{ambiguity}} < 1.0$, the linter generates an explicit "Technical Requirements & Constraints" markdown appendix enumerating the missing signatures, preventing LLM ambiguity.

---

### 3.6 Module 6: Harbor Task Packager & Validation Evidence Bundle

Exports the candidate into a self-contained, Harbor-native directory structure accompanied by an immutable verification proof: `validation_evidence.json`.

#### `validation_evidence.json` Schema
```json
{
  "task_id": "fastapi-jwt-revocation-seam",
  "generated_at": "2026-11-23T15:55:00Z",
  "generator_version": "1.0.0",
  "specification_version": "1.4",
  "provenance": {
    "track": "git_time_travel",
    "repository_url": "https://github.com/example/fastapi-app",
    "base_commit": "a1b2c3d4e5f67890123456789abcdef012345678",
    "target_commit": "b2c3d4e5f67890123456789abcdef0123456789"
  },
  "verification_audit": {
    "gate_1_base_green": {
      "status": "PASSED",
      "tests_run": 42,
      "tests_passed": 42,
      "duration_sec": 4.12
    },
    "gate_2_test_red": {
      "status": "PASSED",
      "tests_run": 45,
      "tests_failed": 3,
      "failed_test_names": [
        "test_revoked_token_raises_401",
        "test_token_revocation_service",
        "test_blacklist_middleware"
      ],
      "duration_sec": 4.35
    },
    "gate_3_gold_green": {
      "status": "PASSED",
      "tests_run": 45,
      "tests_passed": 45,
      "reward_score": 1.0,
      "duration_sec": 5.01
    },
    "gate_4_mutant_red": {
      "status": "PASSED",
      "total_mutants": 5,
      "killed_mutants": 5,
      "kill_rate": 1.0,
      "mutations": [
        { "id": "MUT-1", "type": "operator_invert", "killed": true },
        { "id": "MUT-2", "type": "return_none", "killed": true },
        { "id": "MUT-3", "type": "boundary_shift", "killed": true },
        { "id": "MUT-4", "type": "block_delete", "killed": true },
        { "id": "MUT-5", "type": "status_code_tamper", "killed": true }
      ]
    }
  },
  "ambiguity_audit": {
    "score": 1.0,
    "symbols_checked": 8,
    "symbols_found": 8,
    "missing_symbols": []
  },
  "harbor_lint": {
    "status": "PASSED",
    "errors": 0,
    "warnings": 0
  }
}
```

---

### 3.7 Module 7: Full-Stack Telemetry Console & API

- **Backend:** FastAPI with typed routers, background worker tasks for 4-gate verification runs, and WebSocket endpoints streaming gate step logs in real time.
- **Frontend Console (React 19 + Tailwind + Zustand):**
  - **Seam Graph View:** Interactive visualization of repository dependencies and discovered AST seams.
  - **Candidate Queue:** Real-time queue displaying discovered tasks, difficulty estimates, and file radii.
  - **Gate Execution Telemetry:** Animated step visualizer showing progress across the 4 gates with live terminal log feeds.
  - **Mutant Matrix:** Breakdown of all injected AST mutants and test kill statuses.
  - **Ambiguity Inspector:** Side-by-side diff between `test_outputs.py` asserted contracts and `instruction.md` sections.
  - **Diff Viewer:** Visual side-by-side patch viewer for `reference_patch` and `test_patch`.

---

### 3.8 Module 8: Fail-Safe Offline Demo Engine

- `backend/app/seed/seed_demo.py`: Pre-seeded benchmark tasks across Python, TypeScript, and Go.
- Cached AST graphs and recorded 4-gate execution runs.
- Instant offline toggle enabling full UI demonstration without local Docker daemon or LLM API keys.

---

## 4. Comprehensive 6-Phase Execution Plan

### Phase 1: Foundational Governance, Architecture & Harbor Task Specification
- Deliverables: `docs/HARBOR_TASK_SPEC.md`, `AGENTS.md`, `ARCHITECTURE.md`.
- Acceptance Criteria: Complete technical specification, Harbor spec conformance checklist, folder layout, and architectural invariants approved.

### Phase 2: Deterministic Core — AST Miners, Environment Fingerprinter & Harbor Exporter
- Deliverables:
  - `backend/app/core/tree_sitter_engine.py`: Polyglot AST parser.
  - `backend/app/core/git_miner.py`: Track A Git-Time-Travel miner.
  - `backend/app/core/ast_seam.py`: Track B AST Frontier Seam synthesizer.
  - `backend/app/core/fingerprinter.py`: Polyglot environment fingerprinter.
  - `backend/app/services/task_packager.py`: Harbor task directory packager.
  - Unit tests verifying pure deterministic execution on real and mock repositories.
- Acceptance Criteria: Pure deterministic parsing of commits, lockfiles, and AST seams with zero LLM dependencies; 100% green `pytest` suite.

### Phase 3: The 4-Gate Fail-to-Pass & Mutation Verifier (LangGraph Engine)
- Deliverables:
  - `backend/app/services/verifier_graph.py`: LangGraph state machine orchestrating `BASE_GREEN` $\to$ `TEST_RED` $\to$ `GOLD_GREEN` $\to$ `MUTANT_RED`.
  - `backend/app/services/mutant_engine.py`: AST mutator (operator inversion, return elimination, boundary shift).
  - `backend/app/services/harbor_runner.py`: Wrapper executing Harbor CLI commands (`harbor lint`, `harbor run`).
  - `backend/app/schemas/verifier.py`: Pydantic verification state models.
- Acceptance Criteria: LangGraph state machine reliably stops candidate tasks on any broken gate; calculates mutation kill-score $\geq 0.8$.

### Phase 4: Constrained LLM Layer (`ai/`) & Deterministic Ambiguity Linter
- Deliverables:
  - `backend/app/ai/context_builder.py`: Extracts compressed AST diff slices and interface signatures.
  - `backend/app/ai/prompts/`: Jinja prompt templates for `instruction.md` generation.
  - `backend/app/core/ambiguity_linter.py`: Cross-checker verifying AST asserted symbols against `instruction.md`.
  - `backend/app/ai/client.py`: Structured Pydantic JSON caller (`temperature=0.1`).
- Acceptance Criteria: Generated `instruction.md` passes ambiguity linter with 100% symbol coverage; zero hallucinated external libraries.

### Phase 5: FastAPI Backend & Full-Stack Telemetry Console (React 19 + Zustand)
- Deliverables:
  - `backend/app/main.py` + `routers/`: REST endpoints for task generation, status polling, and WebSocket log streaming.
  - `frontend/`: React 19 application with Vite, Tailwind CSS, Zustand, and Lucide icons.
  - Interactive views: Seam Graph, Candidate Queue, 4-Gate Visualizer, Mutant Matrix, Ambiguity Report, and Monaco Diff Viewer.
- Acceptance Criteria: End-to-end full-stack workflow from repo intake to live gate streaming in the browser UI.

### Phase 6: End-to-End Validation, Fail-Safe Demo Resilience & Packaging
- Deliverables:
  - `backend/app/seed/seed_demo.py` + pre-calculated fixture datasets.
  - Client-side offline fallback switch in the frontend console.
  - Benchmark task generation runs across 3 diverse repositories.
  - Comprehensive documentation, user guide, and demo video script in `README.md`.
- Acceptance Criteria: System runs end-to-end both live (with Docker/LLM) and in 100% offline demo mode with green Harbor linter status on all generated tasks.
