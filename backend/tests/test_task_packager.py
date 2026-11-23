"""Tests for Harbor v1.4 Task Packager & Harbor Lint Integration."""
import json
import os
import tempfile
import tomllib
import pytest

from app.schemas.repo import EnvironmentFingerprint, SupportedLanguage
from app.schemas.task import GateStatus, TaskCandidate, TaskDifficulty, TaskTrack
from app.services.task_packager import TaskPackager


@pytest.fixture
def task_packager() -> TaskPackager:
    return TaskPackager()


@pytest.fixture
def sample_candidate() -> TaskCandidate:
    return TaskCandidate(
        task_id="fastapi-jwt-auth-seam",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Implement JWT Token Revocation Middleware",
        description="Add TokenRevocationService and blacklist middleware to handle expired refresh tokens.",
        difficulty=TaskDifficulty.MEDIUM,
        difficulty_explanation="Requires updating security router and returning HTTP 401 for revoked tokens.",
        tags=["python", "fastapi", "jwt"],
        base_commit="a1b2c3d4e5f67890123456789abcdef012345678",
        target_commit="b2c3d4e5f67890123456789abcdef0123456789",
        affected_files=["app/routers/auth.py", "app/services/token.py"],
        reference_patch="--- a/app/routers/auth.py\n+++ b/app/routers/auth.py\n@@ -10,1 +10,2 @@\n+def revoke_token(): pass\n",
        test_patch="--- a/tests/test_auth.py\n+++ b/tests/test_auth.py\n@@ -5,1 +5,2 @@\n+def test_revocation(): pass\n",
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11.8-slim-bookworm",
            install_command="pip install -e .",
            test_command="pytest -v --tb=short",
        ),
    )


def test_package_task_directory_structure(
    task_packager: TaskPackager,
    sample_candidate: TaskCandidate,
) -> None:
    with tempfile.TemporaryDirectory() as output_dir:
        pkg = task_packager.package_task(sample_candidate, output_dir, validate_lint=True)

        assert os.path.isdir(pkg.task_dir)
        assert os.path.isfile(pkg.instruction_path)
        assert os.path.isfile(pkg.task_toml_path)
        assert os.path.isfile(pkg.dockerfile_path)
        assert os.path.isfile(pkg.solve_script_path)
        assert os.path.isfile(pkg.test_script_path)
        assert os.path.isfile(pkg.validation_evidence_path)

        # 1. Inspect task.toml
        with open(pkg.task_toml_path, "rb") as f:
            cfg = tomllib.load(f)
            assert cfg["schema_version"] == "1.4"
            assert cfg["task"]["name"] == "taskforge/fastapi-jwt-auth-seam"
            assert cfg["metadata"]["difficulty"] == "medium"
            assert cfg["agent"]["user"] == "agent"
            assert cfg["verifier"]["environment_mode"] == "separate"
            assert cfg["verifier"]["user"] == "root"
            assert "artifacts" in cfg

        # 2. Inspect Dockerfile
        with open(pkg.dockerfile_path, "r", encoding="utf-8") as f:
            df = f.read()
            assert "FROM python:3.11.8-slim-bookworm" in df
            assert "useradd -m -s /bin/bash -u 1000 agent" in df
            assert "USER agent" in df

        # 3. Inspect solve.sh
        with open(pkg.solve_script_path, "r", encoding="utf-8") as f:
            solve_sh = f.read()
            assert "patch -p1" in solve_sh
            assert "revoke_token" in solve_sh

        # 4. Inspect test.sh
        with open(pkg.test_script_path, "r", encoding="utf-8") as f:
            test_sh = f.read()
            assert "/logs/verifier/reward.txt" in test_sh
            assert "pytest -v --tb=short" in test_sh

        # 5. Inspect validation_evidence.json
        with open(pkg.validation_evidence_path, "r", encoding="utf-8") as f:
            evidence = json.load(f)
            assert evidence["task_id"] == "fastapi-jwt-auth-seam"
            assert evidence["provenance"]["track"] == "git_time_travel"

        # 6. Verify Harbor Lint Status
        audit = task_packager.validate_with_harbor_lint(pkg.task_dir)
        assert audit.status == GateStatus.PASSED
        assert audit.errors_count == 0
