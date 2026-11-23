"""Tests for Track B: AST Frontier Seam Synthesizer."""
import os
import shutil
import tempfile
import pytest

from app.core.ast_seam import ASTSeamSynthesizer
from app.core.tree_sitter_engine import TreeSitterEngine
from app.schemas.repo import SeamType


@pytest.fixture
def shallow_repo_with_seams():
    """Create a temporary repository representing a single-commit codebase with frontier seams."""
    temp_dir = tempfile.mkdtemp()

    # 1. Abstract interface
    interfaces_file = os.path.join(temp_dir, "storage.py")
    with open(interfaces_file, "w") as f:
        f.write("""from abc import ABC, abstractmethod

class StorageBackend(ABC):
    \"\"\"Abstract cloud storage interface.\"\"\"

    @abstractmethod
    def upload_file(self, bucket: str, key: str, data: bytes) -> bool:
        pass
""")

    # 2. Stubbed FastAPI route handler
    routes_file = os.path.join(temp_dir, "routes.py")
    with open(routes_file, "w") as f:
        f.write("""from fastapi import APIRouter

router = APIRouter()

@router.post("/upload")
async def handle_upload(bucket: str, key: str) -> dict:
    \"\"\"Handle file upload requests.\"\"\"
    raise NotImplementedError("Upload logic not implemented")
""")

    # 3. Caller module invoking storage
    caller_file = os.path.join(temp_dir, "service.py")
    with open(caller_file, "w") as f:
        f.write("""from storage import StorageBackend

def execute_pipeline(backend: StorageBackend):
    backend.upload_file("my-bucket", "data.csv", b"test")
""")

    yield temp_dir

    shutil.rmtree(temp_dir, ignore_errors=True)


def test_discover_frontier_seams(shallow_repo_with_seams):
    synthesizer = ASTSeamSynthesizer(TreeSitterEngine())
    seams = synthesizer.discover_seams_in_repository(shallow_repo_with_seams)

    assert len(seams) >= 2

    # Verify Abstract Interface seam
    abc_seams = [s for s in seams if s.seam_type == SeamType.ABSTRACT_INTERFACE]
    assert len(abc_seams) >= 1
    abc = abc_seams[0]
    assert "StorageBackend" in abc.target_symbol
    assert abc.file_path == "storage.py"

    # Verify Route Registry seam
    route_seams = [s for s in seams if s.seam_type == SeamType.ROUTE_REGISTRY]
    assert len(route_seams) >= 1
    route = route_seams[0]
    assert "handle_upload" in route.target_symbol
    assert route.file_path == "routes.py"
    assert "@router.post" in route.proposed_contract["decorators"][0]
