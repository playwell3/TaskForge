"""Track A: Git-Time-Travel Mining Engine.

Scans git commit history to deterministically discover historical feature commits,
isolates reference patches and test patches, and computes AST diffs.
"""
from __future__ import annotations

import os
import shutil
from typing import List, Optional, Set, Tuple

# Ensure GitPython initializes quietly and locates git on all platforms
os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")
if not os.environ.get("GIT_PYTHON_GIT_EXECUTABLE"):
    git_bin = shutil.which("git")
    if not git_bin:
        for candidate in [
            r"C:\Program Files\Git\cmd\git.exe",
            r"C:\Program Files\Git\bin\git.exe",
            r"C:\Program Files (x86)\Git\cmd\git.exe",
            r"C:\Program Files (x86)\Git\bin\git.exe",
            os.path.expanduser(r"~\AppData\Local\Programs\Git\cmd\git.exe"),
        ]:
            if os.path.isfile(candidate):
                git_bin = candidate
                break
    if git_bin:
        os.environ["GIT_PYTHON_GIT_EXECUTABLE"] = git_bin
        git_dir = os.path.dirname(git_bin)
        if git_dir not in os.environ.get("PATH", ""):
            os.environ["PATH"] = git_dir + os.pathsep + os.environ.get("PATH", "")

try:
    import git
except Exception:
    git = None  # type: ignore

from app.core.tree_sitter_engine import TreeSitterEngine
from app.schemas.repo import (
    ASTDiff,
    HistoricalCommitCandidate,
    SupportedLanguage,
)


class GitMiner:
    """Deterministic Git-Time-Travel miner isolating realistic feature commits."""

    def __init__(self, tree_sitter_engine: Optional[TreeSitterEngine] = None) -> None:
        self.ts_engine = tree_sitter_engine or TreeSitterEngine()

    def is_test_file(self, path: str) -> bool:
        """Determine whether a file path corresponds to a test suite."""
        normalized = path.replace("\\", "/").lower()
        parts = normalized.split("/")
        filename = parts[-1]

        # Directory checks
        if any(p in ("tests", "test", "__tests__", "spec", "specs") for p in parts[:-1]):
            return True

        # Filename prefix / suffix checks
        if filename.startswith("test_") or filename.endswith(("_test.py", ".test.ts", ".test.js", ".spec.ts", ".spec.js", "_spec.rb")):
            return True

        return False

    def is_ignorable_file(self, path: str) -> bool:
        """Check if file is documentation, lockfile, or config."""
        lowered = path.lower()
        ignored_extensions = (
            ".md", ".rst", ".txt", ".png", ".jpg", ".jpeg", ".svg", ".gif",
            ".ico", ".lock", ".yaml", ".yml", ".json", ".toml", ".ini",
            ".gitignore", ".gitattributes", ".dockerignore", ".env", ".example",
        )
        return lowered.endswith(ignored_extensions)

    def mine_repository(
        self,
        repo_path: str,
        max_commits: int = 100,
        min_files: int = 2,
        max_files: int = 6,
    ) -> List[HistoricalCommitCandidate]:
        """Scan repository git history and return qualified feature-development candidates."""
        if not os.path.isdir(repo_path):
            raise FileNotFoundError(f"Repository directory does not exist: {repo_path}")

        if git is None:
            raise RuntimeError("Git executable is not installed or could not be initialized by GitPython.")

        repo = git.Repo(repo_path)
        candidates: List[HistoricalCommitCandidate] = []

        # Iterate commits on current branch
        for commit in repo.iter_commits(max_count=max_commits):
            # Ignore merge commits (must have exactly 1 parent)
            if len(commit.parents) != 1:
                continue

            parent = commit.parents[0]
            diff_index = parent.diff(commit)

            # Collect changed paths
            all_changed: List[str] = []
            source_files: List[str] = []
            test_files: List[str] = []

            for d in diff_index:
                path = d.b_path or d.a_path
                if not path:
                    continue

                all_changed.append(path)
                if self.is_test_file(path):
                    test_files.append(path)
                elif not self.is_ignorable_file(path):
                    source_files.append(path)

            total_code_files = len(source_files) + len(test_files)

            # Invariant: 2 <= files <= 6, touching both source modules and tests
            if total_code_files < min_files or total_code_files > max_files:
                continue
            if not source_files or not test_files:
                continue

            # Compute patches
            try:
                reference_patch = repo.git.diff(parent.hexsha, commit.hexsha, "--", *source_files)
                test_patch = repo.git.diff(parent.hexsha, commit.hexsha, "--", *test_files)
            except Exception:
                continue

            # Compute AST diffs on modified source files
            ast_diffs: List[ASTDiff] = []
            for src_path in source_files:
                lang = self.ts_engine.detect_language_from_path(src_path)
                if lang in (SupportedLanguage.PYTHON, SupportedLanguage.JAVASCRIPT, SupportedLanguage.TYPESCRIPT):
                    old_content = ""
                    new_content = ""
                    try:
                        old_content = (parent.tree / src_path).data_stream.read().decode("utf-8", errors="replace")
                    except Exception:
                        pass
                    try:
                        new_content = (commit.tree / src_path).data_stream.read().decode("utf-8", errors="replace")
                    except Exception:
                        pass

                    if old_content or new_content:
                        diff = self.ts_engine.compute_ast_diff(old_content, new_content, lang, src_path)
                        ast_diffs.append(diff)

            # Calculate Heuristic Quality Score
            # Rewarding commits with new AST symbols, moderate file radius (2-4), and balanced test-to-source ratio
            score = 1.0
            total_added_symbols = sum(len(d.added_symbols) for d in ast_diffs)
            total_modified_symbols = sum(len(d.modified_symbols) for d in ast_diffs)

            if total_added_symbols > 0:
                score += 0.5 * total_added_symbols
            if total_modified_symbols > 0:
                score += 0.3 * total_modified_symbols
            if 2 <= total_code_files <= 4:
                score += 0.4

            candidates.append(
                HistoricalCommitCandidate(
                    commit_hash=commit.hexsha,
                    parent_hash=parent.hexsha,
                    author=str(commit.author),
                    message=commit.message.strip(),
                    committed_at=commit.committed_datetime.isoformat(),
                    files_changed_count=total_code_files,
                    source_files=source_files,
                    test_files=test_files,
                    reference_patch=reference_patch,
                    test_patch=test_patch,
                    ast_diffs=ast_diffs,
                    heuristic_score=round(score, 2),
                )
            )

        # Sort candidates by heuristic score descending
        candidates.sort(key=lambda c: c.heuristic_score, reverse=True)
        return candidates
