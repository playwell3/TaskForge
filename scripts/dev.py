"""
TaskForge — Full-Stack Development Runner
Launches the FastAPI backend and Vite React frontend concurrently.
"""

import sys
import os
import shutil
import subprocess
import signal
import time
from pathlib import Path


def main():
    root_dir = Path(__file__).resolve().parent.parent
    backend_dir = root_dir / "backend"
    frontend_dir = root_dir / "frontend"

    # Virtual environment python
    venv_python = backend_dir / ".venv" / "Scripts" / "python.exe"
    if not venv_python.exists():
        venv_python = backend_dir / ".venv" / "bin" / "python"
    if not venv_python.exists():
        venv_python = Path(sys.executable)

    # Prepare environment with git executable discovery
    env = os.environ.copy()
    env.setdefault("GIT_PYTHON_REFRESH", "quiet")
    if not env.get("GIT_PYTHON_GIT_EXECUTABLE"):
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
            env["GIT_PYTHON_GIT_EXECUTABLE"] = git_bin
            git_dir = os.path.dirname(git_bin)
            if git_dir not in env.get("PATH", ""):
                env["PATH"] = git_dir + os.pathsep + env.get("PATH", "")

    print("=" * 65)
    print(" TASKFORGE FULL-STACK TELEMETRY PLATFORM")
    print(" Conforming to Harbor Task Specification v1.4")
    print("=" * 65)
    print(f"Backend Directory:  {backend_dir}")
    print(f"Frontend Directory: {frontend_dir}")
    print(f"Python Runtime:     {venv_python}")
    print("-" * 65)
    print("Starting FastAPI backend on http://localhost:8000 ...")

    backend_proc = subprocess.Popen(
        [str(venv_python), "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"],
        cwd=str(backend_dir),
        env=env,
    )

    time.sleep(1)

    print("Starting Vite React frontend on http://localhost:5173 ...")
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
    frontend_proc = subprocess.Popen(
        [npm_cmd, "run", "dev"],
        cwd=str(frontend_dir),
    )

    print("\n[OK] TaskForge services running:")
    print("  - Backend API:  http://localhost:8000 (OpenAPI docs at /docs)")
    print("  - Frontend UI:  http://localhost:5173")
    print("\nPress Ctrl+C to terminate both servers.")

    def handle_signal(sig, frame):
        print("\nStopping TaskForge services...")
        backend_proc.terminate()
        frontend_proc.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_signal)

    try:
        backend_proc.wait()
        frontend_proc.wait()
    except KeyboardInterrupt:
        handle_signal(None, None)


if __name__ == "__main__":
    main()
