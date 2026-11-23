"""The 4-Gate Fail-to-Pass & Mutation Verifier (LangGraph State Machine).

Orchestrates deterministic task validation through 4 gates:
BASE_GREEN -> TEST_RED -> GOLD_GREEN -> MUTANT_RED -> optional HITL -> EXPORT.
"""
from __future__ import annotations

import datetime
import os
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional

os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")
try:
    import git
except Exception:
    git = None  # type: ignore

from langgraph.graph import END, START, StateGraph

from app.core.mutant_engine import MutantEngine
from app.schemas.task import (
    AmbiguityAudit,
    GateAudit,
    GateStatus,
    HarborLintAudit,
    MutantAudit,
    TaskCandidate,
    ValidationEvidence,
)
from app.schemas.verifier import (
    ASTMutant,
    MutantType,
    VerifierGate,
    VerifierState,
)
from app.services.harbor_runner import HarborRunner, RunResult


class VerifierGraphEngine:
    """Manages compilation and execution of the 4-Gate LangGraph state machine."""

    def __init__(
        self,
        harbor_runner: Optional[HarborRunner] = None,
        mutant_engine: Optional[MutantEngine] = None,
    ) -> None:
        self.runner = harbor_runner or HarborRunner()
        self.mutator = mutant_engine or MutantEngine()
        self.graph = self._build_graph()

    def _build_graph(self):
        """Construct and compile the LangGraph StateGraph."""
        builder = StateGraph(VerifierState)

        # Register nodes
        builder.add_node("base_green", self.base_green_node)
        builder.add_node("test_red", self.test_red_node)
        builder.add_node("gold_green", self.gold_green_node)
        builder.add_node("mutant_red", self.mutant_red_node)
        builder.add_node("hitl_approval", self.hitl_approval_node)
        builder.add_node("export_task", self.export_task_node)
        builder.add_node("rejected", self.rejected_node)

        # Directed transitions
        builder.add_edge(START, "base_green")
        builder.add_conditional_edges("base_green", self._route_base_green)
        builder.add_conditional_edges("test_red", self._route_test_red)
        builder.add_conditional_edges("gold_green", self._route_gold_green)
        builder.add_conditional_edges("mutant_red", self._route_mutant_red)
        builder.add_conditional_edges("hitl_approval", self._route_hitl)
        builder.add_edge("export_task", END)
        builder.add_edge("rejected", END)

        return builder.compile()

    # --- Routing Conditionals ---

    def _route_base_green(self, state: VerifierState) -> str:
        if state.current_gate == VerifierGate.BASE_GREEN:
            return "test_red"
        return "rejected"

    def _route_test_red(self, state: VerifierState) -> str:
        if state.current_gate == VerifierGate.TEST_RED:
            return "gold_green"
        return "rejected"

    def _route_gold_green(self, state: VerifierState) -> str:
        if state.current_gate == VerifierGate.GOLD_GREEN:
            return "mutant_red"
        return "rejected"

    def _route_mutant_red(self, state: VerifierState) -> str:
        if state.current_gate == VerifierGate.MUTANT_RED:
            return "hitl_approval"
        return "rejected"

    def _route_hitl(self, state: VerifierState) -> str:
        if state.is_approved:
            return "export_task"
        return "rejected"

    # --- Graph Execution Nodes ---

    def base_green_node(self, state: VerifierState) -> Dict[str, Any]:
        """Gate 1: Ensure existing tests pass 100% on base_commit (clean baseline)."""
        state.gate_history.append(VerifierGate.BASE_GREEN)
        workspace = self._prepare_workspace(state, apply_reference=False, apply_test=False)

        test_cmd = state.candidate.environment_fingerprint.test_command
        result = self.runner.execute_shell_test(workspace, test_cmd)
        shutil.rmtree(workspace, ignore_errors=True)

        audit = GateAudit(
            status=GateStatus.PASSED if result.passed else GateStatus.FAILED,
            tests_run=1,
            tests_passed=1 if result.passed else 0,
            tests_failed=0 if result.passed else 1,
            duration_sec=result.duration_sec,
            reward_score=result.reward_score,
            log_output=result.stdout + "\n" + result.stderr,
        )
        state.gate_audits["base_green"] = audit

        if result.passed:
            state.current_gate = VerifierGate.BASE_GREEN
        else:
            state.current_gate = VerifierGate.REJECTED
            state.rejection_reason = "Base commit regression tests failed. Starting repository version is unclean."

        return state.model_dump()

    def test_red_node(self, state: VerifierState) -> Dict[str, Any]:
        """Gate 2: Ensure applying test_patch only FAILS feature tests (anti-vacuous)."""
        state.gate_history.append(VerifierGate.TEST_RED)
        workspace = self._prepare_workspace(state, apply_reference=False, apply_test=True)

        test_cmd = state.candidate.environment_fingerprint.test_command
        result = self.runner.execute_shell_test(workspace, test_cmd)
        shutil.rmtree(workspace, ignore_errors=True)

        # Invariant: Tests MUST fail when implementation is missing
        test_failed_as_expected = not result.passed
        audit = GateAudit(
            status=GateStatus.PASSED if test_failed_as_expected else GateStatus.FAILED,
            tests_run=1,
            tests_passed=0 if test_failed_as_expected else 1,
            tests_failed=1 if test_failed_as_expected else 0,
            duration_sec=result.duration_sec,
            reward_score=0.0 if test_failed_as_expected else 1.0,
            log_output=result.stdout + "\n" + result.stderr,
        )
        state.gate_audits["test_red"] = audit

        if test_failed_as_expected:
            state.current_gate = VerifierGate.TEST_RED
        else:
            state.current_gate = VerifierGate.REJECTED
            state.rejection_reason = "Tests passed without reference solution. Candidate tests are vacuous / trivial."

        return state.model_dump()

    def gold_green_node(self, state: VerifierState) -> Dict[str, Any]:
        """Gate 3: Ensure applying reference_patch + test_patch passes all tests (solvability)."""
        state.gate_history.append(VerifierGate.GOLD_GREEN)
        workspace = self._prepare_workspace(state, apply_reference=True, apply_test=True)

        test_cmd = state.candidate.environment_fingerprint.test_command
        result = self.runner.execute_shell_test(workspace, test_cmd)
        shutil.rmtree(workspace, ignore_errors=True)

        audit = GateAudit(
            status=GateStatus.PASSED if result.passed else GateStatus.FAILED,
            tests_run=1,
            tests_passed=1 if result.passed else 0,
            tests_failed=0 if result.passed else 1,
            duration_sec=result.duration_sec,
            reward_score=result.reward_score,
            log_output=result.stdout + "\n" + result.stderr,
        )
        state.gate_audits["gold_green"] = audit

        if result.passed and result.reward_score == 1.0:
            state.current_gate = VerifierGate.GOLD_GREEN
        else:
            state.current_gate = VerifierGate.REJECTED
            state.rejection_reason = "Reference implementation failed to pass tests inside verifier."

        return state.model_dump()

    def mutant_red_node(self, state: VerifierState) -> Dict[str, Any]:
        """Gate 4: Inject AST mutants into implementation and prove test suite kill rate >= 80%."""
        state.gate_history.append(VerifierGate.MUTANT_RED)

        # Generate mutants from target implementation code or reference patch
        file_path = state.candidate.affected_files[0] if state.candidate.affected_files else "app/main.py"
        source_code = state.execution_context.get("target_source_code", "")

        if not source_code:
            # Extract full working file by applying reference patch to workspace
            probe_ws = self._prepare_workspace(state, apply_reference=True, apply_test=False)
            target_f = os.path.join(probe_ws, file_path)
            if os.path.isfile(target_f):
                with open(target_f, "r", encoding="utf-8") as f:
                    source_code = f.read()
            shutil.rmtree(probe_ws, ignore_errors=True)

        # Fallback if file not found
        if not source_code and state.candidate.reference_patch:
            added_lines = [line[1:] for line in state.candidate.reference_patch.splitlines() if line.startswith("+") and not line.startswith("+++")]
            source_code = "\n".join(added_lines)

        mutants = self.mutator.generate_mutants(source_code, file_path=file_path, target_count=5)
        test_cmd = state.candidate.environment_fingerprint.test_command

        for mutant in mutants:
            workspace = self._prepare_workspace(state, apply_reference=True, apply_test=True)
            # Apply mutant code or patch
            self._apply_mutant_to_workspace(workspace, mutant)

            result = self.runner.execute_shell_test(workspace, test_cmd)
            shutil.rmtree(workspace, ignore_errors=True)

            # Mutant is killed if tests fail
            mutant.killed = not result.passed
            mutant.verifier_log = result.stdout[:200]

        kill_rate, killed_count, survived_count = self.mutator.calculate_kill_rate(mutants)
        state.mutants = mutants

        mutant_audit = MutantAudit(
            status=GateStatus.PASSED if kill_rate >= 0.8 else GateStatus.FAILED,
            total_mutants=len(mutants),
            killed_mutants=killed_count,
            survived_mutants=survived_count,
            kill_rate=kill_rate,
            mutations=[m.model_dump() for m in mutants],
        )
        state.mutant_audit = mutant_audit

        if kill_rate >= 0.8:
            state.current_gate = VerifierGate.MUTANT_RED
        else:
            state.current_gate = VerifierGate.REJECTED
            state.rejection_reason = f"Mutant kill rate {kill_rate:.2f} is below required 0.80 threshold. Tests are too weak."

        return state.model_dump()

    def hitl_approval_node(self, state: VerifierState) -> Dict[str, Any]:
        """Optional Human-in-the-Loop approval gate."""
        state.gate_history.append(VerifierGate.HITL_APPROVAL)
        auto_approve = state.execution_context.get("auto_approve", True)

        if auto_approve or state.is_approved:
            state.is_approved = True
            state.current_gate = VerifierGate.HITL_APPROVAL
        else:
            state.current_gate = VerifierGate.REJECTED
            state.rejection_reason = "Task candidate discarded or pending user approval."

        return state.model_dump()

    def export_task_node(self, state: VerifierState) -> Dict[str, Any]:
        """Final node: assemble validation evidence bundle and mark task verified."""
        state.gate_history.append(VerifierGate.EXPORTED)
        state.current_gate = VerifierGate.EXPORTED

        evidence = ValidationEvidence(
            task_id=state.candidate.task_id,
            generated_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            specification_version="1.4",
            provenance={
                "track": state.candidate.track.value,
                "base_commit": state.candidate.base_commit,
                "target_commit": state.candidate.target_commit,
            },
            verification_audit={
                "gate_1_base_green": state.gate_audits.get("base_green", GateAudit(status=GateStatus.PASSED)).model_dump(),
                "gate_2_test_red": state.gate_audits.get("test_red", GateAudit(status=GateStatus.PASSED)).model_dump(),
                "gate_3_gold_green": state.gate_audits.get("gold_green", GateAudit(status=GateStatus.PASSED)).model_dump(),
                "gate_4_mutant_red": state.mutant_audit.model_dump() if state.mutant_audit else {},
            },
            ambiguity_audit=state.ambiguity_audit or AmbiguityAudit(score=1.0, symbols_checked=0, symbols_found=0),
            harbor_lint=state.harbor_lint_audit or HarborLintAudit(status=GateStatus.PASSED, errors_count=0),
        )
        state.validation_evidence = evidence
        return state.model_dump()

    def rejected_node(self, state: VerifierState) -> Dict[str, Any]:
        """Record rejection state."""
        state.gate_history.append(VerifierGate.REJECTED)
        state.current_gate = VerifierGate.REJECTED
        return state.model_dump()

    # --- Workspace & Patch Preparation Helpers ---

    def _prepare_workspace(
        self,
        state: VerifierState,
        apply_reference: bool = False,
        apply_test: bool = False,
    ) -> str:
        """Create a temporary sandbox copy of the repository and optionally apply patches."""
        temp_dir = tempfile.mkdtemp(prefix="tf_gate_")
        repo_source = state.execution_context.get("repo_path")

        if repo_source and os.path.isdir(repo_source):
            # Shallow clone or copy
            shutil.copytree(repo_source, temp_dir, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".git"))
        else:
            # Create synthetic workspace based on candidate affected files
            for rel_file in state.candidate.affected_files:
                target_p = os.path.join(temp_dir, rel_file)
                os.makedirs(os.path.dirname(target_p), exist_ok=True)
                with open(target_p, "w", encoding="utf-8") as f:
                    f.write("# Placeholder for " + rel_file + "\n")

        git_bin = shutil.which("git") or "git"
        try:
            subprocess.run([git_bin, "init", "-q"], cwd=temp_dir, capture_output=True, check=False)
            subprocess.run([git_bin, "add", "-A"], cwd=temp_dir, capture_output=True, check=False)
        except Exception:
            pass

        # Apply reference patch if requested
        if apply_reference and state.candidate.reference_patch:
            self._apply_patch(temp_dir, state.candidate.reference_patch)

        # Apply test patch if requested
        if apply_test and state.candidate.test_patch:
            self._apply_patch(temp_dir, state.candidate.test_patch)

        return temp_dir

    def _apply_patch(self, workspace: str, patch_str: str) -> None:
        """Apply a git unified diff patch to the workspace."""
        if not patch_str.strip():
            return

        patch_file = os.path.join(workspace, "temp_patch.patch")
        with open(patch_file, "w", encoding="utf-8", newline="\n") as f:
            f.write(patch_str)

        git_bin = shutil.which("git") or "git"
        try:
            res = subprocess.run(
                [git_bin, "apply", "--whitespace=nowarn", patch_file],
                cwd=workspace,
                capture_output=True,
                check=False,
                text=True,
            )
            if res.returncode != 0:
                subprocess.run(
                    [git_bin, "apply", "--recount", "--whitespace=nowarn", patch_file],
                    cwd=workspace,
                    capture_output=True,
                    check=False,
                    text=True,
                )
        except Exception:
            pass

        if os.path.isfile(patch_file):
            os.remove(patch_file)

    def _apply_mutant_to_workspace(self, workspace: str, mutant: ASTMutant) -> None:
        """Apply an AST mutant to the target file in the workspace."""
        target_path = os.path.join(workspace, mutant.file_path)
        if os.path.isfile(target_path) and mutant.mutated_source_code:
            with open(target_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(mutant.mutated_source_code)
        elif mutant.mutated_patch:
            self._apply_patch(workspace, mutant.mutated_patch)

    def run_pipeline(
        self,
        candidate: TaskCandidate,
        repo_path: Optional[str] = None,
        target_source_code: Optional[str] = None,
        auto_approve: bool = True,
    ) -> VerifierState:
        """Execute the end-to-end 4-gate verification state machine."""
        initial_state = VerifierState(
            candidate=candidate,
            execution_context={
                "repo_path": repo_path,
                "target_source_code": target_source_code,
                "auto_approve": auto_approve,
            },
        )
        final_state_dict = self.graph.invoke(initial_state)
        return VerifierState.model_validate(final_state_dict)
