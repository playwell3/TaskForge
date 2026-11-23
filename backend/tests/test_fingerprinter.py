"""Tests for the Polyglot Environment Fingerprinter."""
import os
import shutil
import tempfile
import pytest

from app.core.fingerprinter import EnvironmentFingerprinter
from app.schemas.repo import SupportedLanguage


@pytest.fixture
def fingerprinter() -> EnvironmentFingerprinter:
    return EnvironmentFingerprinter()


def test_fingerprint_python_poetry(fingerprinter: EnvironmentFingerprinter):
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "pyproject.toml"), "w") as f:
            f.write('[project]\nname = "demo"\nrequires-python = ">=3.11"\n')
        with open(os.path.join(td, "poetry.lock"), "w") as f:
            f.write("# poetry lockfile\n")

        fp = fingerprinter.fingerprint_repository(td)
        assert fp.language == SupportedLanguage.PYTHON
        assert fp.package_manager == "poetry"
        assert fp.lock_file == "poetry.lock"
        assert "python:3.11" in fp.base_docker_image
        assert "poetry run pytest" in fp.test_command


def test_fingerprint_node_typescript_pnpm(fingerprinter: EnvironmentFingerprinter):
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "package.json"), "w") as f:
            f.write('{"name": "ts-app", "scripts": {"test": "jest"}, "dependencies": {"typescript": "^5.0.0"}}')
        with open(os.path.join(td, "pnpm-lock.yaml"), "w") as f:
            f.write("lockfileVersion: '9.0'\n")
        with open(os.path.join(td, "tsconfig.json"), "w") as f:
            f.write('{"compilerOptions": {"target": "ES2022"}}')

        fp = fingerprinter.fingerprint_repository(td)
        assert fp.language == SupportedLanguage.TYPESCRIPT
        assert fp.package_manager == "pnpm"
        assert fp.lock_file == "pnpm-lock.yaml"
        assert "node:20" in fp.base_docker_image
        assert fp.test_command == "pnpm test"


def test_fingerprint_rust(fingerprinter: EnvironmentFingerprinter):
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "Cargo.toml"), "w") as f:
            f.write('[package]\nname = "rust_app"\nversion = "0.1.0"\n')
        with open(os.path.join(td, "Cargo.lock"), "w") as f:
            f.write("# cargo lock\n")

        fp = fingerprinter.fingerprint_repository(td)
        assert fp.language == SupportedLanguage.RUST
        assert fp.package_manager == "cargo"
        assert "rust:1.76" in fp.base_docker_image
        assert fp.test_command == "cargo test"


def test_fingerprint_go(fingerprinter: EnvironmentFingerprinter):
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "go.mod"), "w") as f:
            f.write("module example.com/myapp\n\ngo 1.22\n")

        fp = fingerprinter.fingerprint_repository(td)
        assert fp.language == SupportedLanguage.GO
        assert fp.package_manager == "go"
        assert "golang:1.22" in fp.base_docker_image
        assert fp.test_command == "go test -v ./..."


def test_fingerprint_dockerfile(fingerprinter: EnvironmentFingerprinter):
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "Dockerfile"), "w") as f:
            f.write("FROM python:3.11.8-slim-bookworm\nRUN apt-get update\n")

        fp = fingerprinter.fingerprint_repository(td)
        assert fp.language == SupportedLanguage.DOCKER
        assert fp.base_docker_image == "python:3.11.8-slim-bookworm"
