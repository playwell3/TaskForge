"""Tests for Constrained AI Layer, Context Boundary, and LLM Client."""
import pytest

from app.ai.context_builder import ContextBuilder
from app.ai.llm_client import LLMClient
from app.schemas.repo import (
    ASTSymbolType,
    EnvironmentFingerprint,
    FrontierSeam,
    SeamType,
    SupportedLanguage,
)
from app.schemas.task import TaskCandidate, TaskDifficulty, TaskTrack


@pytest.fixture
def context_builder() -> ContextBuilder:
    return ContextBuilder()


@pytest.fixture
def llm_client() -> LLMClient:
    return LLMClient(provider="offline")


def test_context_builder_track_a_compression(context_builder: ContextBuilder):
    """ContextBuilder extracts signatures and test symbols while keeping within token budget."""
    ref_patch = """--- a/app/auth.py
+++ b/app/auth.py
@@ -1,1 +1,7 @@
+def generate_token(user_id: str, expires_in: int = 3600) -> str:
+    return "token_" + user_id
+
+class TokenValidator:
+    def validate(self, token: str) -> bool:
+        return token.startswith("token_")
"""
    test_patch = """--- a/tests/test_auth.py
+++ b/tests/test_auth.py
@@ -1,1 +1,5 @@
+def test_auth():
+    assert generate_token("user_1") == "token_user_1"
+    validator = TokenValidator()
+    assert validator.validate("token_user_1") == True
"""
    candidate = TaskCandidate(
        task_id="auth-token-generation",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Generate User Auth Token",
        description="Implement user token generation and validator.",
        difficulty=TaskDifficulty.MEDIUM,
        base_commit="c0ffee",
        affected_files=["app/auth.py", "tests/test_auth.py"],
        reference_patch=ref_patch,
        test_patch=test_patch,
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11-slim",
            install_command="pip install -e .",
            test_command="pytest tests/test_auth.py -v",
        ),
    )

    context = context_builder.build_track_a_context(candidate, max_tokens=1500)

    assert context.task_id == "auth-token-generation"
    assert "generate_token" in context.allowed_symbols
    assert "TokenValidator" in context.allowed_symbols
    assert len(context.signature_diffs) >= 2
    assert context.token_count_estimate <= 1500
    assert context.is_truncated is False


def test_context_builder_track_b_compression(context_builder: ContextBuilder):
    """ContextBuilder compresses Track B frontier seams into strict interface contracts."""
    seam = FrontierSeam(
        seam_id="seam_s3_storage",
        seam_type=SeamType.ABSTRACT_INTERFACE,
        file_path="app/storage.py",
        target_symbol="S3StorageBackend",
        target_type=ASTSymbolType.CLASS,
        signature="class S3StorageBackend(BaseStorageBackend):",
        description="Implement S3 upload and download handlers.",
        proposed_contract={"target_interface": "BaseStorageBackend"},
    )
    fp = EnvironmentFingerprint(
        language=SupportedLanguage.PYTHON,
        runtime_version="3.11",
        package_manager="pip",
        base_docker_image="python:3.11-slim",
        install_command="pip install -e .",
        test_command="pytest tests/test_storage.py",
    )

    context = context_builder.build_track_b_context(seam, fp, task_id="s3-storage-backend")

    assert context.task_id == "s3-storage-backend"
    assert "S3StorageBackend" in context.allowed_symbols
    assert "BaseStorageBackend" in context.allowed_symbols
    assert context.target_files == ["app/storage.py"]


def test_jinja_prompts_render_cleanly(llm_client: LLMClient, context_builder: ContextBuilder):
    """Jinja prompt templates render without errors and contain negative grounding rules."""
    candidate = TaskCandidate(
        task_id="test-prompt-render",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Prompt Render Verification",
        description="Verify prompt templates.",
        base_commit="a1b2c3",
        affected_files=["app/main.py"],
        reference_patch="+def run_job(job_id: str) -> None:\n+    pass\n",
        test_patch="+assert run_job('job_1') is None\n",
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11-slim",
            install_command="pip install -e .",
            test_command="pytest",
        ),
    )
    context = context_builder.build_track_a_context(candidate)

    # 1. reverse_spec.jinja
    prompt1 = llm_client.render_prompt("reverse_spec.jinja", context=context, title="Test Spec")
    assert "ZERO INVENTED SYMBOLS" in prompt1
    assert "run_job" in prompt1

    # 2. seam_synthesis.jinja
    prompt2 = llm_client.render_prompt("seam_synthesis.jinja", context=context, title="Seam Spec")
    assert "ZERO EXTERNAL PACKAGES" in prompt2

    # 3. spec_patch.jinja
    prompt3 = llm_client.render_prompt(
        "spec_patch.jinja",
        current_instruction="# Existing Doc",
        missing_symbols=["missing_function_call"],
    )
    assert "missing_function_call" in prompt3
    assert "STRICT ARCHITECTURAL INVARIANTS" in prompt3


def test_llm_client_offline_fallback_generation(llm_client: LLMClient, context_builder: ContextBuilder):
    """Offline generation synthesizes complete Harbor instruction with all requirements."""
    candidate = TaskCandidate(
        task_id="offline-calculator-task",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Numeric Calculator Addition",
        description="Implement calculator addition.",
        base_commit="base123",
        affected_files=["app/calc.py"],
        reference_patch="+def add_numbers(x: int, y: int) -> int:\n+    return x + y\n",
        test_patch="+assert add_numbers(2, 3) == 5\n",
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11-slim",
            install_command="pip install -e .",
            test_command="pytest tests/test_calc.py -v",
        ),
    )
    context = context_builder.build_track_a_context(candidate)
    spec = llm_client.generate_instruction(context)

    assert spec.generation_provider == "offline"
    assert "## Overview" in spec.instruction_markdown
    assert "## Requirements" in spec.instruction_markdown
    assert "## Verification" in spec.instruction_markdown
    assert "pytest tests/test_calc.py -v" in spec.instruction_markdown
    assert "add_numbers" in spec.instruction_markdown


def test_llm_client_resilience_on_unreachable_api(context_builder: ContextBuilder):
    """LLM client gracefully falls back to deterministic generator when API is unreachable."""
    client = LLMClient(provider="openai", api_key="sk-fake-invalid-key-demo")
    candidate = TaskCandidate(
        task_id="resilience-task",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Resilience Check",
        description="Verify offline fallback.",
        base_commit="base999",
        affected_files=["app/service.py"],
        reference_patch="+def ping() -> str:\n+    return 'pong'\n",
        test_patch="+assert ping() == 'pong'\n",
        environment_fingerprint=EnvironmentFingerprint(
            language=SupportedLanguage.PYTHON,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11-slim",
            install_command="pip install -e .",
            test_command="pytest",
        ),
    )
    context = context_builder.build_track_a_context(candidate)

    # Must NOT throw an exception; must smoothly fall back to offline spec
    spec = client.generate_instruction(context)
    assert spec is not None
    assert "ping" in spec.instruction_markdown
    assert "## Verification" in spec.instruction_markdown
