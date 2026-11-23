"""TaskForge FastAPI Application Entrypoint."""
from __future__ import annotations

import os
import shutil
import sys

# Ensure GitPython initializes cleanly across all Windows / MSYS2 / Unix environments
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

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import demo, repos, tasks, verifier
from app.seed.seed_demo import get_demo_tasks, get_demo_verifier_state
from app.services.task_registry import registry


# Pre-seed demo tasks and their verified states for instantaneous offline availability
demo_tasks = get_demo_tasks()
for t in demo_tasks:
    registry.add_task(t)
    registry.save_verification(t.task_id, get_demo_verifier_state(t.task_id))


app = FastAPI(
    title="TaskForge API",
    version="1.0.0",
    description="Automated, Deterministic-First Benchmark Task Generation Factory for Harbor Task Spec v1.4",
)

# Enable CORS for Vite frontend development and production hosting
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Thin Routers
app.include_router(repos.router)
app.include_router(tasks.router)
app.include_router(verifier.router)
app.include_router(demo.router)


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    """Healthcheck endpoint."""
    return {
        "status": "healthy",
        "service": "TaskForge Coding Task Factory",
        "harbor_spec": "1.4",
        "tasks_in_registry": len(registry.list_tasks()),
    }
