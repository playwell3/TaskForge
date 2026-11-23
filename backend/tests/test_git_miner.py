"""Tests for Track A: Git-Time-Travel Mining Engine."""
import os
import shutil
import tempfile
import git
import pytest

from app.core.git_miner import GitMiner
from app.core.tree_sitter_engine import TreeSitterEngine


@pytest.fixture
def synthetic_git_repo():
    """Create a temporary git repository with multi-commit feature history."""
    temp_dir = tempfile.mkdtemp()
    repo = git.Repo.init(temp_dir)

    # Configure author
    repo.config_writer().set_value("user", "name", "TaskForge Tester").release()
    repo.config_writer().set_value("user", "email", "tester@taskforge.dev").release()

    # Commit 0: Initial setup
    src_dir = os.path.join(temp_dir, "src")
    tests_dir = os.path.join(temp_dir, "tests")
    os.makedirs(src_dir, exist_ok=True)
    os.makedirs(tests_dir, exist_ok=True)

    calc_file = os.path.join(src_dir, "calc.py")
    test_file = os.path.join(tests_dir, "test_calc.py")
    readme_file = os.path.join(temp_dir, "README.md")

    with open(calc_file, "w") as f:
        f.write("def add(a: int, b: int) -> int:\n    return a + b\n")

    with open(test_file, "w") as f:
        f.write("from src.calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")

    with open(readme_file, "w") as f:
        f.write("# Calculator Project\n")

    repo.index.add(["src/calc.py", "tests/test_calc.py", "README.md"])
    commit_0 = repo.index.commit("Initial commit: basic addition and tests")

    # Commit 1: Feature addition (touching 2 files: src/calc.py and tests/test_calc.py)
    with open(calc_file, "a") as f:
        f.write("\ndef multiply(a: int, b: int) -> int:\n    return a * b\n")

    with open(test_file, "a") as f:
        f.write("\nfrom src.calc import multiply\n\ndef test_multiply():\n    assert multiply(2, 3) == 6\n")

    repo.index.add(["src/calc.py", "tests/test_calc.py"])
    commit_1 = repo.index.commit("feat: implement multiplication and corresponding unit test")

    # Commit 2: Documentation update only (should be ignored)
    with open(readme_file, "a") as f:
        f.write("\nNow supports multiplication.\n")

    repo.index.add(["README.md"])
    repo.index.commit("docs: update README with multiplication info")

    yield temp_dir, commit_0.hexsha, commit_1.hexsha

    shutil.rmtree(temp_dir, ignore_errors=True)


def test_git_miner_isolates_feature_commit(synthetic_git_repo):
    repo_path, c0_sha, c1_sha = synthetic_git_repo
    miner = GitMiner(TreeSitterEngine())

    candidates = miner.mine_repository(repo_path, max_commits=10)

    # Only Commit 1 touches both source and test files
    assert len(candidates) == 1
    cand = candidates[0]

    assert cand.commit_hash == c1_sha
    assert cand.parent_hash == c0_sha
    assert "src/calc.py" in cand.source_files
    assert "tests/test_calc.py" in cand.test_files
    assert "def multiply" in cand.reference_patch
    assert "def test_multiply" in cand.test_patch
    assert cand.files_changed_count == 2
    assert cand.heuristic_score > 1.0

    # Verify AST diff detected the added symbol
    assert len(cand.ast_diffs) == 1
    ast_diff = cand.ast_diffs[0]
    assert len(ast_diff.added_symbols) == 1
    assert ast_diff.added_symbols[0].name == "multiply"
