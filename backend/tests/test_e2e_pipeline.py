"""
End-to-End Pipeline Integration Test for TaskForge.

Validates the full deterministic lifecycle:
1. Git repository time-travel mining (Track A)
2. Polyglot environment fingerprinting
3. AST context compression
4. Instruction generation & deterministic ambiguity linting
5. Deterministic AST mutant injection
6. Harbor Task Spec v1.4 packaging and validation
"""

import shutil
import tempfile
import git
import pytest
try:
    import tomllib
except ImportError:
    import tomli as tomllib
from pathlib import Path

from app.core.git_miner import GitMiner
from app.core.tree_sitter_engine import TreeSitterEngine
from app.core.fingerprinter import EnvironmentFingerprinter
from app.core.ambiguity_linter import AmbiguityLinter
from app.core.mutant_engine import MutantEngine
from app.ai.context_builder import ContextBuilder
from app.services.task_packager import TaskPackager
from app.schemas.repo import SupportedLanguage
from app.schemas.task import TaskCandidate, TaskDifficulty, TaskTrack


@pytest.fixture
def sample_e2e_repo():
    """Create a temporary git repository simulating real feature development."""
    tmpdir = tempfile.mkdtemp(prefix="taskforge_e2e_")
    repo = git.Repo.init(tmpdir)
    tmp_path = Path(tmpdir)

    # Configure git author
    repo.config_writer().set_value("user", "name", "TaskForge Tester").release()
    repo.config_writer().set_value("user", "email", "tester@taskforge.dev").release()

    # 1. Base commit: project structure + lockfile
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "e2e-service"\nversion = "0.1.0"\ndependencies = ["pytest"]\n'
    )
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "__init__.py").write_text("")
    (tmp_path / "app" / "service.py").write_text(
        "def ping() -> str:\n    return 'pong'\n"
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "__init__.py").write_text("")
    (tmp_path / "tests" / "test_service.py").write_text(
        "from app.service import ping\n\ndef test_ping():\n    assert ping() == 'pong'\n"
    )

    repo.git.add(all=True)
    base_commit = repo.index.commit("Initial baseline repository commit")

    # 2. Feature commit: add voucher discount calculator
    (tmp_path / "app" / "voucher.py").write_text(
        """class VoucherCalculator:
    def calculate_discount(self, amount: float, code: str) -> float:
        if code == "SAVE20":
            return round(amount * 0.20, 2)
        return 0.0
"""
    )
    (tmp_path / "tests" / "test_voucher.py").write_text(
        """from app.voucher import VoucherCalculator

def test_voucher_discount():
    calc = VoucherCalculator()
    assert calc.calculate_discount(100.0, "SAVE20") == 20.0
    assert calc.calculate_discount(50.0, "INVALID") == 0.0
"""
    )

    repo.git.add(all=True)
    feature_commit = repo.index.commit("feat: implement VoucherCalculator discount engine")

    yield tmp_path, repo, base_commit.hexsha, feature_commit.hexsha

    shutil.rmtree(tmpdir, ignore_errors=True)


def test_full_e2e_pipeline_generates_valid_harbor_package(sample_e2e_repo):
    """Verify that full pipeline mines, lints, mutates, and exports a valid Harbor task."""
    repo_path, repo, base_sha, feat_sha = sample_e2e_repo

    # Step 1: Track A Git Time-Travel Mining
    miner = GitMiner(TreeSitterEngine())
    candidates = miner.mine_repository(str(repo_path), max_commits=10)
    assert len(candidates) >= 1

    candidate_commit = candidates[0]
    assert candidate_commit.commit_hash == feat_sha
    assert candidate_commit.parent_hash == base_sha
    assert len(candidate_commit.source_files) >= 1
    assert len(candidate_commit.test_files) >= 1
    assert "calculate_discount" in candidate_commit.reference_patch
    assert "test_voucher_discount" in candidate_commit.test_patch

    # Step 2: Polyglot Environment Fingerprinter
    fingerprinter = EnvironmentFingerprinter()
    fingerprint = fingerprinter.fingerprint_repository(str(repo_path))
    assert fingerprint.language == SupportedLanguage.PYTHON
    assert fingerprint.package_manager in ["pip", "poetry", "uv"]

    # Step 3: AST Context Compression
    task_candidate = TaskCandidate(
        task_id="e2e-py-voucher-calculator",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Voucher Calculator Discount Engine",
        description="Calculate percentage discounts based on validated promotional voucher codes.",
        difficulty=TaskDifficulty.EASY,
        difficulty_explanation="Straightforward code match with basic arithmetic.",
        tags=["python", "ecommerce", "discounts"],
        base_commit=base_sha,
        target_commit=feat_sha,
        affected_files=["app/voucher.py", "tests/test_voucher.py"],
        reference_patch=candidate_commit.reference_patch,
        test_patch=candidate_commit.test_patch,
        environment_fingerprint=fingerprint,
    )

    builder = ContextBuilder()
    compressed_ctx = builder.build_track_a_context(task_candidate, max_tokens=1200)
    assert compressed_ctx.token_count_estimate <= 1200
    assert "VoucherCalculator" in compressed_ctx.allowed_symbols or "calculate_discount" in compressed_ctx.allowed_symbols

    # Step 4: Instruction Ambiguity Linting & Auto-Patching
    raw_instruction = """# Task: Voucher Calculator

Implement a `VoucherCalculator` class.
The discount calculation must return the correct discounted amount.
"""
    linter = AmbiguityLinter()
    lint_result = linter.lint_instruction(
        instruction_md=raw_instruction,
        test_patch=candidate_commit.test_patch,
        auto_patch=True,
    )
    assert lint_result is not None
    final_instruction = lint_result.patched_instruction
    assert "calculate_discount" in final_instruction or "VoucherCalculator" in final_instruction
    task_candidate.instruction_markdown = final_instruction

    # Step 5: Deterministic AST Mutation Injection
    mutant_engine = MutantEngine()
    voucher_code = """class VoucherCalculator:
    def calculate_discount(self, amount: float, code: str) -> float:
        if code == "SAVE20":
            return round(amount * 0.20, 2)
        return 0.0
"""
    mutants = mutant_engine.generate_mutants(voucher_code, file_path="app/voucher.py")
    assert len(mutants) >= 1
    for m in mutants:
        assert m.mutant_type in ["comparison_invert", "return_none", "boundary_shift", "statement_delete", "boolean_invert"]

    # Step 6: Harbor v1.4 Task Packaging
    export_tmp = tempfile.mkdtemp(prefix="taskforge_export_")
    packager = TaskPackager()
    package = packager.package_task(task_candidate, output_dir=export_tmp)

    try:
        task_dir = Path(package.task_dir)
        assert task_dir.exists()

        # Check required files per Harbor Spec v1.4
        assert (task_dir / "instruction.md").exists()
        assert (task_dir / "task.toml").exists()
        assert (task_dir / "environment" / "Dockerfile").exists()
        assert (task_dir / "solution" / "solve.sh").exists()
        assert (task_dir / "tests" / "test.sh").exists()
        assert (task_dir / "validation_evidence.json").exists()

        # Parse task.toml
        toml_content = (task_dir / "task.toml").read_text(encoding="utf-8")
        parsed_toml = tomllib.loads(toml_content)
        assert parsed_toml["schema_version"] == "1.4"
        assert parsed_toml["task"]["name"] == "taskforge/e2e-py-voucher-calculator"
        assert parsed_toml["verifier"]["environment_mode"] == "separate"
        assert parsed_toml["artifacts"][0]["source"] == "/workspace"

        # Check solve.sh and test.sh permissions / contents
        solve_sh = (task_dir / "solution" / "solve.sh").read_text(encoding="utf-8")
        assert "patch -p1" in solve_sh or "git apply" in solve_sh
        assert "VoucherCalculator" in solve_sh

        test_sh = (task_dir / "tests" / "test.sh").read_text(encoding="utf-8")
        assert "/logs/verifier/reward.txt" in test_sh

    finally:
        shutil.rmtree(export_tmp, ignore_errors=True)
