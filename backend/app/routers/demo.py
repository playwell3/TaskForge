"""Offline demo dataset seed router."""
from __future__ import annotations

from typing import Any, Dict, List
from fastapi import APIRouter

from app.schemas.task import TaskCandidate
from app.seed.seed_demo import get_demo_tasks, get_demo_verifier_state
from app.services.task_registry import registry

router = APIRouter(prefix="/api/demo", tags=["Demo"])


@router.get("/load")
def load_demo_dataset() -> Dict[str, Any]:
    """Load precomputed offline tasks and 4-gate verification telemetry into active registry."""
    tasks = get_demo_tasks()
    for task in tasks:
        registry.add_task(task)

    # Attach precomputed verification state to the primary rate-limiter task
    verifier_state = get_demo_verifier_state("demo-py-rate-limiter")
    registry.save_verification("demo-py-rate-limiter", verifier_state)

    return {
        "status": "success",
        "message": "Demo tasks and 4-gate telemetry successfully seeded.",
        "tasks_count": len(tasks),
        "tasks": [t.model_dump() for t in tasks],
    }
