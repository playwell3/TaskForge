"""In-memory state registry for repository analysis, task candidates, and verifier state."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from app.schemas.task import TaskCandidate
from app.schemas.verifier import VerifierState


class TaskRegistry:
    """Singleton in-memory task and verification state store."""

    def __init__(self) -> None:
        self._tasks: Dict[str, TaskCandidate] = {}
        self._analyses: Dict[str, Any] = {}
        self._verifications: Dict[str, VerifierState] = {}

    def add_task(self, task: TaskCandidate) -> None:
        self._tasks[task.task_id] = task

    def get_task(self, task_id: str) -> Optional[TaskCandidate]:
        return self._tasks.get(task_id)

    def list_tasks(self) -> List[TaskCandidate]:
        return list(self._tasks.values())

    def save_analysis(self, repo_id: str, analysis: Dict[str, Any]) -> None:
        self._analyses[repo_id] = analysis

    def get_analysis(self, repo_id: str) -> Optional[Dict[str, Any]]:
        return self._analyses.get(repo_id)

    def save_verification(self, task_id: str, state: VerifierState) -> None:
        self._verifications[task_id] = state

    def get_verification(self, task_id: str) -> Optional[VerifierState]:
        return self._verifications.get(task_id)

    def clear(self) -> None:
        self._tasks.clear()
        self._analyses.clear()
        self._verifications.clear()


# Global singleton registry
registry = TaskRegistry()
