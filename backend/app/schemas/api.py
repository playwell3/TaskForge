"""REST API request and response schemas."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.repo import (
    EnvironmentFingerprint,
    FrontierSeam,
    HistoricalCommitCandidate,
    SupportedLanguage,
)
from app.schemas.task import TaskCandidate, TaskTrack


class AnalyzeRepoRequest(BaseModel):
    repo_path: str = Field(..., description="Local repository path or clone directory")
    max_commits: int = Field(default=50, description="Max historical commits to mine")


class AnalyzeRepoResponse(BaseModel):
    repo_path: str
    fingerprint: EnvironmentFingerprint
    git_candidates: List[HistoricalCommitCandidate] = Field(default_factory=list)
    frontier_seams: List[FrontierSeam] = Field(default_factory=list)
    summary: Dict[str, Any] = Field(default_factory=dict)


class GenerateTaskRequest(BaseModel):
    track: TaskTrack
    repo_path: str
    commit_hash: Optional[str] = None
    seam_id: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None


class GenerateNarrativeTaskRequest(BaseModel):
    graph: Dict[str, Any] = Field(..., description="Validated/tweaked DialogueGraph JSON payload")
    min_coverage: float = Field(default=0.0, ge=0.0, le=1.0, description="Required ending coverage ratio")
    title: Optional[str] = None


class VerifyTaskRequest(BaseModel):
    auto_approve: bool = Field(default=True, description="Automatically approve HITL gate")
    repo_path: Optional[str] = Field(default=None, description="Optional path to base repository")


class ExportTaskResponse(BaseModel):
    task_id: str
    task_dir: str
    task_toml_path: str
    instruction_path: str
    dockerfile_path: str
    solve_script_path: str
    test_script_path: str
    validation_evidence_path: str
    lint_passed: bool
