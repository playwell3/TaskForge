"""Tests for the 4-Gate Fail-to-Pass & Mutation Verifier (LangGraph State Machine)."""
import os
import shutil
import tempfile
import pytest

from app.core.mutant_engine import MutantEngine
from app.graph.verifier_graph import VerifierGraphEngine
from app.schemas.repo import EnvironmentFingerprint, SupportedLanguage
from app.schemas.task import TaskCandidate, TaskDifficulty, TaskTrack
from app.schemas.verifier import MutantType, VerifierGate


@pytest.fixture
def mutant_engine() -> MutantEngine:
    return MutantEngine()


@pytest.fixture
def verifier_engine() -> VerifierGraphEngine:
    return VerifierGraphEngine()


@pytest.fixture
def base_repo_dir():
    """Create a temporary repository with clean baseline test suite."""
    temp_dir = tempfile.mkdtemp()
    src_dir = os.path.join(temp_dir, "app")
    tests_dir = os.path.join(temp_dir, "tests")
    os.makedirs(src_dir, exist_ok=True)
    os.makedirs(tests_dir, exist_ok=True)

    # Base implementation: basic addition
    with open(os.path.join(src_dir, "calculator.py"), "w", encoding="utf-8") as f:
        f.write("""def add(a: int, b: int) -> int:
    return a + b
""")

    # Base tests: 100% green
    with open(os.path.join(tests_dir, "test_calculator.py"), "w", encoding="utf-8") as f:
        f.write("""from app.calculator import add

def test_add():
    assert add(1, 2) == 3
""")

    yield temp_dir

    shutil.rmtree(temp_dir, ignore_errors=True)


def test_ast_mutant_engine_generates_diverse_mutants(mutant_engine: MutantEngine):
    source_code = """
def check_access(age: int, is_admin: bool) -> bool:
    if age >= 18 and is_admin:
        return True
    return False
"""
    mutants = mutant_engine.generate_mutants(source_code, file_path="app/auth.py", target_count=4)

    assert len(mutants) >= 3
    types = {m.mutant_type for m in mutants}
    # Should include comparison inverts, boolean inverts, boundary shifts, or return none
    assert len(types) >= 2

    # Check comparison inversion mutant
    cmp_mutants = [m for m in mutants if m.mutant_type == MutantType.COMPARISON_INVERT]
    if cmp_mutants:
        assert "<" in cmp_mutants[0].mutated_code_snippet or ">=" in cmp_mutants[0].original_code_snippet

    # Verify unified diff is generated
    for m in mutants:
        assert m.mutated_patch.startswith("--- a/app/auth.py")
        assert m.mutant_id.startswith("MUT-")


def test_verifier_graph_valid_task_passes_all_gates(
    verifier_engine: VerifierGraphEngine,
    base_repo_dir: str,
):
    """A valid, high-rigor task should pass BASE_GREEN -> TEST_RED -> GOLD_GREEN -> MUTANT_RED -> EXPORTED."""
    # Reference patch adds clamp function with boundary and comparison checks
    ref_patch = """--- a/app/calculator.py
+++ b/app/calculator.py
@@ -2,1 +2,8 @@
     return a + b
+
+def clamp(val: int, min_val: int, max_val: int) -> int:
+    if val < min_val:
+        return min_val
+    if val > max_val:
+        return max_val
+    return val
"""

    # Feature test patch tests clamp with rigorous boundary assertions
    test_patch = """--- a/tests/test_calculator.py
+++ b/tests/test_calculator.py
@@ -4,1 +4,9 @@
     assert add(1, 2) == 3
+
+def test_clamp():
+    from app.calculator import clamp
+    assert clamp(5, 10, 20) == 10
+    assert clamp(25, 10, 20) == 20
+    assert clamp(15, 10, 20) == 15
+    assert clamp(10, 10, 20) == 10
+    assert clamp(20, 10, 20) == 20
"""

    candidate = TaskCandidate(
        task_id="valid-calculator-clamp-task",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Add Numeric Clamp Function",
        description="Implement clamp(val: int, min_val: int, max_val: int) -> int with boundary testing.",
        difficulty=TaskDifficulty.EASY,
        base_commit="a1b2c3d4",
        target_commit="b2c3d4e5",
        affected_files=["app/calculator.py", "tests/test_calculator.py"],
        reference_patch=ref_patch,
        test_patch=test_patch,
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11.8-slim-bookworm",
            install_command="pip install -e .",
            test_command="pytest tests/test_calculator.py -v",
        ),
    )

    final_state = verifier_engine.run_pipeline(
        candidate=candidate,
        repo_path=base_repo_dir,
        auto_approve=True,
    )

    # Invariant: Must reach EXPORTED state
    assert final_state.current_gate == VerifierGate.EXPORTED
    assert final_state.is_approved is True
    assert final_state.validation_evidence is not None

    # Check 4 gate audits
    assert final_state.gate_audits["base_green"].status.value == "PASSED"
    assert final_state.gate_audits["test_red"].status.value == "PASSED"
    assert final_state.gate_audits["gold_green"].status.value == "PASSED"
    assert final_state.mutant_audit.status.value == "PASSED"
    assert final_state.mutant_audit.kill_rate >= 0.8


def test_verifier_graph_rejects_vacuous_tests(
    verifier_engine: VerifierGraphEngine,
    base_repo_dir: str,
):
    """A task with vacuous tests (tests that pass even without implementation) must be REJECTED at TEST_RED."""
    # Vacuous test patch (assert 1 == 1 passes immediately without code change)
    vacuous_test_patch = """--- a/tests/test_calculator.py
+++ b/tests/test_calculator.py
@@ -4,1 +4,4 @@
     assert add(1, 2) == 3
+
+def test_vacuous_feature():
+    assert 1 == 1
"""

    candidate = TaskCandidate(
        task_id="vacuous-test-task",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Vacuous Test Candidate",
        description="A flawed candidate whose tests pass trivially.",
        difficulty=TaskDifficulty.EASY,
        base_commit="a1b2c3d4",
        affected_files=["app/calculator.py", "tests/test_calculator.py"],
        reference_patch="",
        test_patch=vacuous_test_patch,
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11.8-slim-bookworm",
            install_command="pip install -e .",
            test_command="pytest tests/test_calculator.py -v",
        ),
    )

    final_state = verifier_engine.run_pipeline(
        candidate=candidate,
        repo_path=base_repo_dir,
        auto_approve=True,
    )

    # Invariant: Must be rejected at TEST_RED
    assert final_state.current_gate == VerifierGate.REJECTED
    assert "vacuous" in final_state.rejection_reason.lower()
    assert final_state.gate_audits["test_red"].status.value == "FAILED"


def test_verifier_graph_rejects_broken_base(verifier_engine: VerifierGraphEngine):
    """A task whose base repository tests already fail must be REJECTED at BASE_GREEN."""
    temp_dir = tempfile.mkdtemp()
    tests_dir = os.path.join(temp_dir, "tests")
    os.makedirs(tests_dir, exist_ok=True)

    # Broken baseline test
    with open(os.path.join(tests_dir, "test_broken.py"), "w", encoding="utf-8") as f:
        f.write("def test_fails(): assert 1 == 2\n")

    candidate = TaskCandidate(
        task_id="broken-base-task",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Broken Base Candidate",
        description="Fails at gate 1.",
        base_commit="a1b2c3d4",
        reference_patch="",
        test_patch="",
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11.8-slim-bookworm",
            install_command="pip install -e .",
            test_command="pytest tests/test_broken.py -v",
        ),
    )

    try:
        final_state = verifier_engine.run_pipeline(
            candidate=candidate,
            repo_path=temp_dir,
            auto_approve=True,
        )

        assert final_state.current_gate == VerifierGate.REJECTED
        assert "base commit" in final_state.rejection_reason.lower()
        assert final_state.gate_audits["base_green"].status.value == "FAILED"
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
