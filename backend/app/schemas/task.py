"""TaskForge candidate, Harbor task package, and validation evidence schemas."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.repo import (
    EnvironmentFingerprint,
    FrontierSeam,
    HistoricalCommitCandidate,
    SupportedLanguage,
)


class TaskTrack(str, Enum):
    TRACK_A_GIT_TIME_TRAVEL = "git_time_travel"
    TRACK_B_AST_FRONTIER_SEAM = "ast_frontier_seam"
    TRACK_C_NARRATIVE_GRAPH = "narrative_state_machine"


class TaskDifficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class TaskAuthor(BaseModel):
    name: str = "TaskForge Generator"
    email: str = "engineering@taskforge.dev"


class GateStatus(str, Enum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class GateAudit(BaseModel):
    status: GateStatus
    tests_run: int = 0
    tests_passed: int = 0
    tests_failed: int = 0
    duration_sec: float = 0.0
    reward_score: Optional[float] = None
    log_output: Optional[str] = None
    failed_test_names: List[str] = Field(default_factory=list)


class MutantAudit(BaseModel):
    status: GateStatus
    total_mutants: int = 0
    killed_mutants: int = 0
    survived_mutants: int = 0
    kill_rate: float = 0.0
    mutations: List[Dict[str, Any]] = Field(default_factory=list)


class AmbiguityAudit(BaseModel):
    status: GateStatus = GateStatus.PASSED
    score: float = 1.0
    symbols_checked: int = 0
    symbols_found: int = 0
    missing_symbols: List[str] = Field(default_factory=list)
    auto_patched: bool = False
    patched_instruction: Optional[str] = None


class HarborLintAudit(BaseModel):
    status: GateStatus
    errors_count: int = 0
    warnings_count: int = 0
    findings: List[Dict[str, Any]] = Field(default_factory=list)


class ValidationEvidence(BaseModel):
    task_id: str
    generated_at: str
    generator_version: str = "0.1.0"
    specification_version: str = "1.4"
    provenance: Dict[str, Any]
    verification_audit: Dict[str, Any]
    ambiguity_audit: AmbiguityAudit
    harbor_lint: HarborLintAudit


class TaskCandidate(BaseModel):
    task_id: str
    track: TaskTrack
    language: SupportedLanguage
    title: str
    description: str
    difficulty: TaskDifficulty = TaskDifficulty.MEDIUM
    difficulty_explanation: str = ""
    tags: List[str] = Field(default_factory=list)
    base_commit: str
    target_commit: Optional[str] = None
    repo_url: Optional[str] = None
    affected_files: List[str] = Field(default_factory=list)
    reference_patch: str
    test_patch: str
    fail_to_pass: List[str] = Field(default_factory=list)
    pass_to_pass: List[str] = Field(default_factory=list)
    environment_fingerprint: EnvironmentFingerprint
    instruction_markdown: Optional[str] = None
    git_candidate: Optional[HistoricalCommitCandidate] = None
    frontier_seam: Optional[FrontierSeam] = None
    narrative_graph: Optional[Dict[str, Any]] = None
    min_coverage: float = 0.0


class HarborTaskPackage(BaseModel):
    task_slug: str
    task_dir: str
    task_toml_path: str
    instruction_path: str
    dockerfile_path: str
    solve_script_path: str
    test_script_path: str
    validation_evidence_path: Optional[str] = None
    lint_passed: bool = False
