# AGENTS.md — TaskForge System Governance & Architectural Invariants

**System:** TaskForge (Track 1: Coding Task Factory)  
**Target Standard:** Harbor Task Specification v1.4 / Terminal-Bench 2.0  
**Authority:** Master Rulebook for All Future Agent Turns & Engineering Work

---

## 1. Core Mission & Philosophy

TaskForge is an automated, deterministic-first task generation factory that ingests any software repository and outputs high-fidelity, Harbor-compliant benchmark tasks. Each generated task package includes:
1. An identified, reproducible starting repository version (`base_commit`).
2. An unambiguous, grounded instruction specification (`instruction.md`).
3. A hermetic execution environment (`environment/Dockerfile` + `task.toml`).
4. An oracle reference implementation (`solution/solve.sh`).
5. A comprehensive verifier test suite (`tests/test.sh` + test files).
6. A mathematically validated evidence audit proving Fail-to-Pass rigor (`BASE_GREEN` → `TEST_RED` → `GOLD_GREEN` → `MUTANT_RED`).

### The Golden Rule: "Deterministic-First, LLM-Second"
- **NEVER** use an LLM for operations that can be solved deterministically with AST parsers, graph algorithms, git traversal, or regex linters.
- The LLM is strictly an **articulation and synthesis engine**, constrained by structured context and Pydantic schemas. It never discovers, extracts, or validates repository ground truths on its own.

---

## 2. Architectural Invariants (Non-Negotiable)

Every agent and human contributor must adhere to these 6 core invariants across all development phases:

### Invariant 1: Hybrid Task Discovery Engine (100% Deterministic in Phase 1–2)
- **Track A (Git-Time-Travel Mining):**
  - Traverses `git log` to find historical feature commits touching 2–6 files spanning both source modules and test suites.
  - Generates Tree-sitter AST diffs (AST node additions, signature changes, call-graph additions).
  - Rewinds HEAD to `parent_commit` (`base_commit`) as the starting version of the task.
  - Automatically isolates `test_patch` and `reference_patch`.
- **Track B (AST "Frontier Seam" Synthesis):**
  - For shallow-history or single-commit repos, deterministic AST analysis builds dependency call graphs, identifies unimplemented abstract base classes / interfaces, inspects route registries (FastAPI routes, Express endpoints, etc.), and locates natural extension points ("frontier seams").
- **Polyglot Environment Fingerprinter:**
  - Deterministically inspects build manifests and lockfiles (`pyproject.toml`, `poetry.lock`, `package.json`, `package-lock.json`, `Cargo.toml`, `Cargo.lock`, `go.mod`, `Dockerfile`).
  - Emits pinned, reproducible Harbor container specifications with zero human intervention.

### Invariant 2: Constrained, Externalized AI Layer (`ai/`)
- **Context Boundary:** All prompts consume *only* compressed AST diffs, extracted signatures, and symbol dependencies prepared by `backend/app/ai/context_builder.py`. **Raw repository dumps or unstructured multi-file concatenations are strictly prohibited.**
- **Prompt Isolation:** Prompts live in dedicated `.jinja` or `.txt` templates under `backend/app/ai/prompts/`. No inline raw prompt strings in Python service files.
- **Inference Constraints:**
  - `temperature = 0.1` (deterministic sampling).
  - Pydantic v2 structured schemas enforced on all outputs (`expect_json = True`).
- **Negative Grounding Enforced:** Prompts must explicitly instruct the model:
  - Do not introduce new external libraries or packages not already in the repository manifest.
  - Reference existing imports, helper functions, and class hierarchies.
  - Use exact naming for all symbols, classes, exceptions, and endpoints discovered in the AST.

### Invariant 3: The 4-Gate Fail-to-Pass + Mutation Verifier (LangGraph State Machine)
Validation is orchestrated as a directed state machine governed by LangGraph. A candidate task package is **REJECTED** if it fails any gate:
1. `BASE_GREEN`: Existing repo tests pass 100% at `base_commit`. (Ensures the starting version is clean).
2. `TEST_RED`: Applying only `test_patch` against `base_commit` fails the new feature tests with assertion errors (not syntax/import crashes). (Proves tests are not vacuous).
3. `GOLD_GREEN`: Applying `reference_patch` + `test_patch` passes all new feature tests and existing regression tests inside Harbor's verifier container, outputting `reward.txt = 1`. (Proves solvability).
4. `MUTANT_RED`: Injecting 3–5 AST mutants (e.g., inverting conditionals `<` to `>=`, replacing return values with `None`, deleting statement blocks) into `reference_patch` must cause `test_patch` to fail ≥80% of the time (kill rate ≥ 0.8). (Proves test rigor and eliminates weak/tautological assertions).
5. **Human-in-the-Loop Review (HITL):** Optional review state where candidate tasks can be previewed, edited, or approved before export.

### Invariant 4: Deterministic Ambiguity Linter
- Prior to finalizing `instruction.md`, an automated linter inspects `test_patch` using Tree-sitter to extract:
  - All asserted symbols, classes, and method names.
  - All expected exception classes and HTTP error codes.
  - All boundary values, default parameters, and expected return types.
- The linter verifies that every single extracted symbol and contract requirement is explicitly mentioned in `instruction.md`. If discrepancies exist, it either auto-patches the markdown or halts the export pipeline with an `AmbiguityError`.

### Invariant 5: 100% Harbor Interoperability
- Every exported task directory conforms to Harbor Spec v1.4 (see [docs/HARBOR_TASK_SPEC.md](file:///c:/Users/prakh/OneDrive/Desktop/Master Folder/Hackathons/TaskForge/docs/HARBOR_TASK_SPEC.md)).
- Must pass `harbor lint <task_dir> --select ALL` with zero errors.
- Must execute cleanly under `harbor run --agent oracle --dataset-path <task_dir>`.

### Invariant 6: Fail-Safe Demo Resilience
- The system must function seamlessly in evaluation, judging, and demo environments where live Docker or cloud LLM APIs may be inaccessible.
- `backend/app/seed/seed_demo.py` and precomputed fallback datasets provide pre-mined tasks, cached AST graphs, and simulated 4-gate verification logs.
- The frontend includes an "Offline / Demo Replay" switch for uninterrupted demonstration.

---

## 3. Repository Directory Structure & Boundaries

```text
TaskForge/
├── AGENTS.md                               # [THIS FILE] System governance & constraints
├── ARCHITECTURE.md                         # Full technical architecture & Phase 1 spec
├── README.md                               # Project documentation & quickstart
├── docs/
│   ├── HARBOR_TASK_SPEC.md                 # Official Harbor task reference
│   └── API_SPEC.md                         # OpenAPI/REST endpoint specifications
├── backend/
│   ├── pyproject.toml                      # Backend dependencies (FastAPI, LangGraph, etc.)
│   ├── app/
│   │   ├── main.py                         # FastAPI application entrypoint
│   │   ├── config.py                       # Application settings & environment vars
│   │   ├── core/                           # Deterministic engines (AST, Git, Lockfiles)
│   │   │   ├── git_miner.py                # Track A: Git-Time-Travel miner
│   │   │   ├── ast_seam.py                 # Track B: AST Frontier Seam synthesizer
│   │   │   ├── fingerprinter.py            # Polyglot environment fingerprinter
│   │   │   ├── tree_sitter_engine.py       # Polyglot Tree-sitter AST parser
│   │   │   └── ambiguity_linter.py         # Deterministic instruction ambiguity linter
│   │   ├── services/                       # Business logic & orchestration
│   │   │   ├── verifier_graph.py           # LangGraph 4-Gate State Machine
│   │   │   ├── mutant_engine.py            # AST mutation injection & kill-rate evaluator
│   │   │   ├── task_packager.py            # Harbor task package exporter
│   │   │   └── harbor_runner.py            # Native Harbor CLI execution wrapper
│   │   ├── ai/                             # Constrained LLM layer
│   │   │   ├── client.py                   # LLM client wrapper (Gemini / Anthropic / OpenAI)
│   │   │   ├── context_builder.py          # AST diff compressor & grounding builder
│   │   │   └── prompts/                    # Standalone Jinja/txt templates
│   │   │       ├── instruction_gen.jinja
│   │   │       └── test_synthesis.jinja
│   │   ├── schemas/                        # Pydantic v2 schemas
│   │   │   ├── task.py                     # Task package & candidate schemas
│   │   │   ├── verifier.py                 # 4-Gate execution state & evidence schemas
│   │   │   └── repo.py                     # Repository analysis & AST seam schemas
│   │   ├── routers/                        # Thin API controllers
│   │   │   ├── tasks.py                    # Task generation & export endpoints
│   │   │   ├── repos.py                    # Repository intake & analysis endpoints
│   │   │   ├── verifier.py                 # Verification trigger & streaming endpoints
│   │   │   └── demo.py                     # Demo seed data endpoints
│   │   └── seed/                           # Fail-safe offline datasets & mocks
│   │       ├── seed_demo.py                # Dataset seeder
│   │       └── fixtures/                   # Pre-calculated ASTs & 4-gate telemetry
│   └── tests/                              # Pytest test suite
│       ├── test_git_miner.py
│       ├── test_ast_seam.py
│       ├── test_fingerprinter.py
│       ├── test_ambiguity_linter.py
│       ├── test_mutant_engine.py
│       └── test_verifier_graph.py
├── frontend/                               # React 19 + Vite + Tailwind CSS + Zustand
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── src/
│   │   ├── App.tsx                         # Main dashboard console
│   │   ├── components/
│   │   │   ├── SeamGraph.tsx               # Dependency & seam visualization
│   │   │   ├── CandidateQueue.tsx          # Task candidate inspection & selection
│   │   │   ├── GateExecutionViewer.tsx     # Live 4-Gate state machine telemetry
│   │   │   ├── MutantMatrix.tsx            # AST mutant kill-score visualizer
│   │   │   ├── AmbiguityReport.tsx         # Ambiguity linter pass/fail inspector
│   │   │   └── DiffViewer.tsx              # Split diff viewer (solution vs test vs base)
│   │   ├── stores/                         # Zustand state management
│   │   │   ├── useTaskStore.ts
│   │   │   └── useVerifierStore.ts
│   │   └── mock/                           # Client-side fallback datasets for demo
├── tasks_output/                           # Default output directory for generated Harbor tasks
└── scripts/
    ├── dev.sh                              # Run backend + frontend concurrently
    └── lint_all_tasks.sh                   # Run harbor lint against all generated tasks
```

---

## 4. Engineering Standards & Conventions

### 4.1 Python Standards
- Python 3.11+.
- Strict typing with `mypy` or `pyright`; all function signatures must be fully type-annotated.
- Pydantic v2 for all schema serialization, request/response models, and LLM structured outputs.
- Asynchronous execution (`async def`) for I/O and process calls; CPU-bound AST operations dispatched to worker pools if needed.
- `ruff` for formatting and linting.

### 4.2 Frontend Standards
- React 19 with TypeScript.
- Tailwind CSS for modern, high-density telemetry UI.
- Zustand for lightweight, reactive state stores.
- Lucide React for consistent UI iconography.
- Monaco Editor or lightweight diff components for AST patch inspection.

### 4.3 Testing Standards
- Unit tests required for every core module in `backend/app/core/` and `backend/app/services/`.
- No PR or phase is marked complete without green `pytest` runs.
- Mock external network calls and Harbor sandbox executions during unit testing.

---

## 5. Rules for Future LLM & Human Turns

1. **Do not deviate from the 6-Phase Execution Plan.** Work systematically through milestones.
2. **Do not create bloated single files.** Keep routers thin, business logic in services, and deterministic algorithms in `core/`.
3. **Respect the boundary of `ai/context_builder.py`.** When crafting prompts or calling LLMs, only pass structured AST diffs, extracted signatures, and symbol catalogs.
4. **Never bypass Harbor linting.** When generating or modifying task export logic, test with `harbor lint` conventions.
5. **Preserve Demo Mode.** Always keep `seed_demo.py` and mock fixtures updated whenever schemas change so the application can run 100% offline at any second.
