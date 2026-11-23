"""Repository intake and deterministic analysis router."""
from __future__ import annotations

import os
from fastapi import APIRouter, HTTPException, status

from app.core.ast_seam import ASTSeamSynthesizer
from app.core.fingerprinter import Fingerprinter
from app.core.git_miner import GitMiner
from app.schemas.api import AnalyzeRepoRequest, AnalyzeRepoResponse
from app.services.task_registry import registry

router = APIRouter(prefix="/api/repos", tags=["Repositories"])


@router.post("/analyze", response_model=AnalyzeRepoResponse)
def analyze_repository(request: AnalyzeRepoRequest) -> AnalyzeRepoResponse:
    """Deterministically analyze repository manifests, git commits, and AST frontier seams."""
    repo_path = os.path.abspath(request.repo_path)
    if not os.path.isdir(repo_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repository directory does not exist: {repo_path}",
        )

    # 1. Environment Fingerprint
    fingerprinter = Fingerprinter()
    fingerprint = fingerprinter.fingerprint(repo_path)

    # 2. Track A: Git Time-Travel Mining (if valid git repo)
    git_miner = GitMiner()
    git_candidates = []
    if os.path.isdir(os.path.join(repo_path, ".git")):
        try:
            git_candidates = git_miner.mine_feature_commits(repo_path, max_commits=request.max_commits)
        except Exception:
            git_candidates = []

    # 3. Track B: AST Frontier Seam Discovery
    ast_seam = ASTSeamSynthesizer()
    frontier_seams = []
    try:
        frontier_seams = ast_seam.discover_frontier_seams(repo_path)
    except Exception:
        frontier_seams = []

    response_data = AnalyzeRepoResponse(
        repo_path=repo_path,
        fingerprint=fingerprint,
        git_candidates=git_candidates,
        frontier_seams=frontier_seams,
        summary={
            "language": fingerprint.language.value,
            "runtime_version": fingerprint.runtime_version,
            "package_manager": fingerprint.package_manager,
            "git_candidates_count": len(git_candidates),
            "frontier_seams_count": len(frontier_seams),
        },
    )

    registry.save_analysis(repo_path, response_data.model_dump())
    return response_data
