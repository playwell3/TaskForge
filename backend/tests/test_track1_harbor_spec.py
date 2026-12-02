"""Tests for Innodata Track 1 Harbor spec compliance (fail_to_pass.json, pass_to_pass.json, 40-char base_commit)."""
from __future__ import annotations

import json
from pathlib import Path
import tomllib

from app.schemas.repo import EnvironmentFingerprint, SupportedLanguage
from app.schemas.task import TaskCandidate, TaskTrack
from app.services.task_packager import TaskPackager


def test_track1_click_package_emits_fail_and_pass_json_and_pins_repo(tmp_path: Path) -> None:
    base_sha = "a" * 40
    candidate = TaskCandidate(
        task_id="click-custom-feature-1",
        track=TaskTrack.TRACK_B_AST_FRONTIER_SEAM,
        language=SupportedLanguage.PYTHON,
        title="Add Custom Param Validation Hook",
        description="Add a validation hook for Click parameters.",
        base_commit=base_sha,
        repo_url="https://github.com/pallets/click.git",
        affected_files=["src/click/core.py"],
        reference_patch="--- a/src/click/core.py\n+++ b/src/click/core.py\n@@ -1 +1 @@\n+pass\n",
        test_patch=(
            "--- a/tests/test_validation_hook.py\n"
            "+++ b/tests/test_validation_hook.py\n"
            "@@ -0,0 +1,4 @@\n"
            "+def test_hook_valid():\n"
            "+    assert True\n"
            "+def test_hook_invalid():\n"
            "+    assert True\n"
        ),
        fail_to_pass=[
            "tests/test_validation_hook.py::test_hook_valid",
            "tests/test_validation_hook.py::test_hook_invalid",
        ],
        pass_to_pass=["tests/test_basic.py::test_echo"],
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            install_command="pip install --no-cache-dir -e . pytest==8.3.4",
            test_command="pytest -q",
            base_docker_image="python:3.11-slim",
        ),
        instruction_markdown=(
            "# Task\nImplement `test_hook_valid` and `test_hook_invalid` in `src/click/core.py`.\n"
        ),
    )

    packager = TaskPackager()
    pkg = packager.package_task(candidate, str(tmp_path), validate_lint=True)
    assert pkg.lint_passed is True

    task_dir = Path(pkg.task_dir)
    f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
    p2p = json.loads((task_dir / "tests" / "pass_to_pass.json").read_text(encoding="utf-8"))
    assert f2p == [
        "tests/test_validation_hook.py::test_hook_valid",
        "tests/test_validation_hook.py::test_hook_invalid",
    ]
    assert p2p == ["tests/test_basic.py::test_echo"]

    toml_data = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
    assert toml_data["metadata"]["base_commit"] == base_sha
    assert toml_data["metadata"]["repo_url"] == "https://github.com/pallets/click.git"

    dockerfile_text = (task_dir / "environment" / "Dockerfile").read_text(encoding="utf-8")
    assert f"git clone https://github.com/pallets/click.git /workspace" in dockerfile_text
    assert f"git checkout {base_sha}" in dockerfile_text

    test_sh_text = (task_dir / "tests" / "test.sh").read_text(encoding="utf-8")
    assert "/tests/fail_to_pass.json" in test_sh_text
    assert "/tests/pass_to_pass.json" in test_sh_text
