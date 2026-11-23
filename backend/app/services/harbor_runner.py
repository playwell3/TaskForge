"""Harbor Harness Runner Service.

Executes Harbor CLI commands (linting and oracle runs) with isolated
local subprocess execution fallbacks for environments without live Docker engines.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.task import GateStatus, HarborLintAudit
from app.services.task_packager import TaskPackager


class RunResult(BaseModel):
    passed: bool
    reward_score: float
    duration_sec: float
    stdout: str
    stderr: str
    exit_code: int
    used_docker: bool = False
    reward_file_path: Optional[str] = None


class HarborRunner:
    """Wrapper managing Harbor CLI executions and isolated local fallbacks."""

    def __init__(
        self,
        harbor_executable: Optional[str] = None,
        prefer_local_fallback: bool = False,
    ) -> None:
        self.packager = TaskPackager(harbor_executable=harbor_executable)
        self.harbor_bin = self.packager.harbor_bin
        self.prefer_local_fallback = prefer_local_fallback

    def lint_task(self, task_dir: str) -> HarborLintAudit:
        """Run static validation against task directory using Harbor CLI."""
        return self.packager.validate_with_harbor_lint(task_dir)

    def is_docker_available(self) -> bool:
        """Check if Docker daemon is responsive."""
        docker_bin = shutil.which("docker")
        if not docker_bin:
            return False
        try:
            res = subprocess.run(
                [docker_bin, "info"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            return res.returncode == 0
        except Exception:
            return False

    def run_oracle(
        self,
        task_dir: str,
        timeout_sec: float = 180.0,
    ) -> RunResult:
        """Execute task using the Harbor Oracle agent (solution/solve.sh + tests/test.sh)."""
        # If Docker is available and local fallback is not explicitly forced, run native Harbor
        if not self.prefer_local_fallback and self.is_docker_available() and self.harbor_bin:
            return self._run_harbor_oracle_cli(task_dir, timeout_sec)

        # Fallback to local isolated execution runner
        return self.run_local_task(task_dir, run_solution=True, timeout_sec=timeout_sec)

    def _run_harbor_oracle_cli(
        self,
        task_dir: str,
        timeout_sec: float,
    ) -> RunResult:
        """Run `harbor run --agent oracle --dataset-path <task_dir>`."""
        start_time = time.time()
        cmd = [
            self.harbor_bin,
            "run",
            "--agent",
            "oracle",
            "--dataset-path",
            task_dir,
        ]

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                check=False,
            )
            duration = round(time.time() - start_time, 2)

            # Read reward score from output
            reward = 1.0 if "Reward = 1" in proc.stdout or proc.returncode == 0 else 0.0
            return RunResult(
                passed=reward == 1.0,
                reward_score=reward,
                duration_sec=duration,
                stdout=proc.stdout,
                stderr=proc.stderr,
                exit_code=proc.returncode,
                used_docker=True,
            )
        except Exception as e:
            duration = round(time.time() - start_time, 2)
            return RunResult(
                passed=False,
                reward_score=0.0,
                duration_sec=duration,
                stdout="",
                stderr=str(e),
                exit_code=1,
                used_docker=True,
            )

    def run_local_task(
        self,
        task_dir: str,
        run_solution: bool = True,
        timeout_sec: float = 120.0,
    ) -> RunResult:
        """Execute task solution and verifier scripts in an isolated local subprocess."""
        start_time = time.time()
        solve_script = os.path.join(task_dir, "solution", "solve.sh")
        test_script = os.path.join(task_dir, "tests", "test.sh")

        # Create temporary logs/verifier directory to capture reward.txt
        logs_dir = os.path.join(task_dir, "logs", "verifier")
        os.makedirs(logs_dir, exist_ok=True)
        reward_file = os.path.join(logs_dir, "reward.txt")

        # Sanitize pre-existing reward file as required by Harbor
        if os.path.isfile(reward_file):
            os.remove(reward_file)

        stdout_chunks: List[str] = []
        stderr_chunks: List[str] = []

        # 1. Execute solution/solve.sh if requested
        if run_solution and os.path.isfile(solve_script):
            bash_bin = shutil.which("bash") or "bash"
            try:
                solve_proc = subprocess.run(
                    [bash_bin, solve_script],
                    cwd=task_dir,
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec / 2,
                    check=False,
                )
                stdout_chunks.append(f"=== SOLUTION STDOUT ===\n{solve_proc.stdout}")
                stderr_chunks.append(f"=== SOLUTION STDERR ===\n{solve_proc.stderr}")
            except Exception as ex:
                stderr_chunks.append(f"Solution execution failed: {ex}")

        # 2. Execute tests/test.sh (verifier)
        verifier_exit = 0
        if os.path.isfile(test_script):
            bash_bin = shutil.which("bash") or "bash"
            try:
                test_proc = subprocess.run(
                    [bash_bin, test_script],
                    cwd=task_dir,
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec / 2,
                    check=False,
                )
                verifier_exit = test_proc.returncode
                stdout_chunks.append(f"=== VERIFIER STDOUT ===\n{test_proc.stdout}")
                stderr_chunks.append(f"=== VERIFIER STDERR ===\n{test_proc.stderr}")
            except Exception as ex:
                verifier_exit = 1
                stderr_chunks.append(f"Verifier execution failed: {ex}")

        duration = round(time.time() - start_time, 2)

        # Check reward.txt output
        reward_score = 0.0
        if os.path.isfile(reward_file):
            try:
                with open(reward_file, "r", encoding="utf-8") as rf:
                    val = rf.read().strip()
                    reward_score = float(val) if val else 0.0
            except Exception:
                reward_score = 0.0

        passed = reward_score == 1.0 or (verifier_exit == 0 and "Verification Passed" in "\n".join(stdout_chunks))

        return RunResult(
            passed=passed,
            reward_score=reward_score if reward_score > 0 else (1.0 if passed else 0.0),
            duration_sec=duration,
            stdout="\n".join(stdout_chunks),
            stderr="\n".join(stderr_chunks),
            exit_code=verifier_exit,
            used_docker=False,
            reward_file_path=reward_file,
        )

    def execute_shell_test(
        self,
        working_dir: str,
        test_command: str,
        timeout_sec: float = 60.0,
    ) -> RunResult:
        """Run a test command in a given directory and return execution metrics."""
        start_time = time.time()
        try:
            # Use virtualenv python if pytest is invoked with quoted executable path
            cmd = test_command
            if test_command.startswith("pytest") and os.path.isfile(sys.executable):
                cmd = f'"{sys.executable}" -m {test_command}'

            env = os.environ.copy()
            env["PYTHONPATH"] = working_dir + os.pathsep + env.get("PYTHONPATH", "")

            proc = subprocess.run(
                cmd,
                cwd=working_dir,
                shell=True,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                check=False,
            )
            duration = round(time.time() - start_time, 2)
            passed = proc.returncode == 0
            return RunResult(
                passed=passed,
                reward_score=1.0 if passed else 0.0,
                duration_sec=duration,
                stdout=proc.stdout,
                stderr=proc.stderr,
                exit_code=proc.returncode,
                used_docker=False,
            )
        except Exception as e:
            duration = round(time.time() - start_time, 2)
            return RunResult(
                passed=False,
                reward_score=0.0,
                duration_sec=duration,
                stdout="",
                stderr=str(e),
                exit_code=1,
                used_docker=False,
            )
