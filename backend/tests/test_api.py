"""Integration tests for FastAPI REST routers and streaming endpoints."""
import os
import shutil
import tempfile
import pytest
from fastapi import HTTPException

from app.main import health_check
from app.routers.demo import load_demo_dataset
from app.routers.repos import analyze_repository
from app.routers.tasks import export_task, get_task, list_tasks
from app.routers.verifier import (
    generate_verification_events,
    get_verification_status,
    stream_verification_telemetry,
)
from app.schemas.api import AnalyzeRepoRequest
from app.services.task_registry import registry


def test_healthcheck():
    """GET /api/health returns 200 and healthy status."""
    data = health_check()
    assert data["status"] == "healthy"
    assert data["harbor_spec"] == "1.4"
    assert data["tasks_in_registry"] >= 2


def test_demo_load():
    """GET /api/demo/load successfully seeds demo tasks and telemetry."""
    data = load_demo_dataset()
    assert data["status"] == "success"
    assert data["tasks_count"] >= 2
    assert len(data["tasks"]) >= 2


def test_list_tasks():
    """GET /api/tasks returns list of registered tasks."""
    tasks = list_tasks()
    assert isinstance(tasks, list)
    assert len(tasks) >= 2


def test_get_task_by_id():
    """GET /api/tasks/{task_id} returns candidate task details."""
    task = get_task("demo-py-rate-limiter")
    assert task.task_id == "demo-py-rate-limiter"
    assert task.language.value == "python"
    assert "TokenBucketRateLimiter" in task.instruction_markdown


def test_get_task_not_found():
    """GET /api/tasks/{nonexistent} raises 404 HTTPException."""
    with pytest.raises(HTTPException) as exc_info:
        get_task("non-existent-task-id-123")
    assert exc_info.value.status_code == 404


def test_analyze_repo_not_found():
    """POST /api/repos/analyze raises 404 for nonexistent path."""
    with pytest.raises(HTTPException) as exc_info:
        analyze_repository(AnalyzeRepoRequest(repo_path="/path/that/does/not/exist"))
    assert exc_info.value.status_code == 404


def test_analyze_repo_valid():
    """POST /api/repos/analyze detects fingerprints and frontier seams."""
    temp_dir = tempfile.mkdtemp()
    try:
        # Create pyproject.toml
        with open(os.path.join(temp_dir, "pyproject.toml"), "w") as f:
            f.write('[project]\nname = "test-pkg"\nversion = "0.1.0"\n')
        # Create module with abstract seam
        src_dir = os.path.join(temp_dir, "app")
        os.makedirs(src_dir, exist_ok=True)
        with open(os.path.join(src_dir, "service.py"), "w") as f:
            f.write("from abc import ABC, abstractmethod\n\nclass BaseWorker(ABC):\n    @abstractmethod\n    def run(self):\n        pass\n")

        res = analyze_repository(AnalyzeRepoRequest(repo_path=temp_dir))
        assert res.fingerprint.language.value == "python"
        assert len(res.frontier_seams) >= 1
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_export_task():
    """GET /api/tasks/{id}/export packages task in Harbor format."""
    temp_export = tempfile.mkdtemp()
    try:
        res = export_task(
            task_id="demo-py-rate-limiter",
            output_dir=temp_export,
            validate_lint=False,
        )
        assert res.task_id == "demo-py-rate-limiter"
        assert os.path.isfile(res.task_toml_path)
        assert os.path.isfile(res.instruction_path)
        assert os.path.isfile(res.validation_evidence_path)
    finally:
        shutil.rmtree(temp_export, ignore_errors=True)


def test_get_verification_status():
    """GET /api/tasks/{id}/verify retrieves pre-verified 4-gate telemetry."""
    state = get_verification_status("demo-py-rate-limiter")
    assert state.current_gate.value == "EXPORTED"
    assert state.mutant_audit.kill_rate == 1.0
    assert len(state.mutants) == 5


def test_stream_telemetry():
    """GET /api/tasks/{id}/stream streams SSE events for 4 gates."""
    # Test streaming response initialization
    response = stream_verification_telemetry("demo-py-rate-limiter", delay=0.0)
    assert response.status_code == 200
    assert response.media_type == "text/event-stream"

    # Test event stream content directly
    events = list(generate_verification_events("demo-py-rate-limiter", delay=0.0))
    full_text = "".join(events)

    assert "connected" in full_text
    assert "BASE_GREEN" in full_text
    assert "TEST_RED" in full_text
    assert "GOLD_GREEN" in full_text
    assert "MUTANT_RED" in full_text
    assert "[DONE]" in full_text
