"""Tests for the polyglot Tree-sitter static analysis engine."""
import pytest

from app.core.tree_sitter_engine import TreeSitterEngine
from app.schemas.repo import ASTSymbolType, SupportedLanguage


@pytest.fixture
def ts_engine() -> TreeSitterEngine:
    return TreeSitterEngine()


def test_language_detection(ts_engine: TreeSitterEngine) -> None:
    assert ts_engine.detect_language_from_path("app/main.py") == SupportedLanguage.PYTHON
    assert ts_engine.detect_language_from_path("src/index.ts") == SupportedLanguage.TYPESCRIPT
    assert ts_engine.detect_language_from_path("src/component.tsx") == SupportedLanguage.TYPESCRIPT
    assert ts_engine.detect_language_from_path("utils.js") == SupportedLanguage.JAVASCRIPT
    assert ts_engine.detect_language_from_path("main.rs") == SupportedLanguage.RUST
    assert ts_engine.detect_language_from_path("server.go") == SupportedLanguage.GO
    assert ts_engine.detect_language_from_path("Dockerfile") == SupportedLanguage.DOCKER


def test_python_symbol_extraction(ts_engine: TreeSitterEngine) -> None:
    code = """
from abc import ABC, abstractmethod

class BaseService(ABC):
    \"\"\"Abstract base service.\"\"\"

    @abstractmethod
    def execute(self, payload: dict) -> bool:
        pass

@app.post("/items")
async def create_item(name: str, price: float = 0.0) -> dict:
    \"\"\"Create a new item in database.\"\"\"
    return {"name": name, "price": price}
"""
    symbols = ts_engine.extract_symbols(code, SupportedLanguage.PYTHON, "service.py")
    sym_dict = {s.name: s for s in symbols}

    assert "BaseService" in sym_dict
    assert sym_dict["BaseService"].symbol_type == ASTSymbolType.CLASS
    assert sym_dict["BaseService"].is_abstract is True
    assert sym_dict["BaseService"].docstring == "Abstract base service."

    assert "BaseService.execute" in sym_dict
    assert sym_dict["BaseService.execute"].symbol_type == ASTSymbolType.METHOD
    assert sym_dict["BaseService.execute"].is_abstract is True

    assert "create_item" in sym_dict
    item_func = sym_dict["create_item"]
    assert item_func.symbol_type == ASTSymbolType.FUNCTION
    assert item_func.is_async is True
    assert "name: str" in item_func.parameters[0]
    assert item_func.return_type == "dict"
    assert item_func.docstring == "Create a new item in database."


def test_typescript_symbol_extraction(ts_engine: TreeSitterEngine) -> None:
    code = """
export interface AuthStrategy {
    authenticate(token: string): boolean;
}

export class JwtStrategy implements AuthStrategy {
    async authenticate(token: string): Promise<boolean> {
        return token.length > 0;
    }
}
"""
    symbols = ts_engine.extract_symbols(code, SupportedLanguage.TYPESCRIPT, "auth.ts")
    sym_dict = {s.name: s for s in symbols}

    assert "AuthStrategy" in sym_dict
    assert sym_dict["AuthStrategy"].symbol_type == ASTSymbolType.INTERFACE
    assert sym_dict["AuthStrategy"].is_abstract is True

    assert "JwtStrategy" in sym_dict
    assert sym_dict["JwtStrategy"].symbol_type == ASTSymbolType.CLASS

    assert "JwtStrategy.authenticate" in sym_dict
    assert sym_dict["JwtStrategy.authenticate"].is_async is True


def test_ast_diff_computation(ts_engine: TreeSitterEngine) -> None:
    old_code = """
def add(a: int, b: int) -> int:
    return a + b
"""
    new_code = """
def add(a: int, b: int, c: int = 0) -> int:
    return a + b + c

def multiply(a: int, b: int) -> int:
    return a * b
"""
    diff = ts_engine.compute_ast_diff(old_code, new_code, SupportedLanguage.PYTHON, "calc.py")

    assert len(diff.added_symbols) == 1
    assert diff.added_symbols[0].name == "multiply"

    assert len(diff.modified_symbols) == 1
    assert diff.modified_symbols[0].name == "add"

    assert diff.added_lines_count > 0


def test_unimplemented_markers(ts_engine: TreeSitterEngine) -> None:
    code = """
def stub_one():
    pass

def stub_two():
    raise NotImplementedError("Not ready yet")

def active_func():
    return 42
"""
    markers = ts_engine.find_unimplemented_markers(code, SupportedLanguage.PYTHON)
    lines = [m[0] for m in markers]
    assert len(markers) >= 2
    assert 3 in lines  # pass
    assert 6 in lines  # NotImplementedError
