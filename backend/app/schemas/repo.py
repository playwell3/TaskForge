"""Repository, AST analysis, and environment fingerprinting schemas."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SupportedLanguage(str, Enum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    RUST = "rust"
    GO = "go"
    DOCKER = "docker"
    UNKNOWN = "unknown"


class ASTSymbolType(str, Enum):
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"
    INTERFACE = "interface"
    ROUTE = "route"
    VARIABLE = "variable"


class ASTSymbol(BaseModel):
    name: str
    symbol_type: ASTSymbolType
    file_path: str
    start_line: int
    end_line: int
    parameters: List[str] = Field(default_factory=list)
    return_type: Optional[str] = None
    docstring: Optional[str] = None
    is_async: bool = False
    is_abstract: bool = False
    decorators: List[str] = Field(default_factory=list)


class ASTCallEdge(BaseModel):
    caller: str
    callee: str
    file_path: str
    line_number: int


class ASTDiff(BaseModel):
    file_path: str
    language: SupportedLanguage
    added_symbols: List[ASTSymbol] = Field(default_factory=list)
    modified_symbols: List[ASTSymbol] = Field(default_factory=list)
    removed_symbols: List[ASTSymbol] = Field(default_factory=list)
    added_lines_count: int = 0
    removed_lines_count: int = 0


class SeamType(str, Enum):
    ABSTRACT_INTERFACE = "abstract_interface"
    ROUTE_REGISTRY = "route_registry"
    STRATEGY_PATTERN = "strategy_pattern"
    LEAF_HOOK = "leaf_hook"


class FrontierSeam(BaseModel):
    seam_id: str
    seam_type: SeamType
    file_path: str
    target_symbol: str
    target_type: ASTSymbolType
    signature: str
    docstring: Optional[str] = None
    existing_callers: List[str] = Field(default_factory=list)
    description: str
    proposed_contract: Dict[str, Any] = Field(default_factory=dict)


class EnvironmentFingerprint(BaseModel):
    language: SupportedLanguage
    runtime_version: str
    package_manager: str
    manifest_file: Optional[str] = None
    lock_file: Optional[str] = None
    base_docker_image: str
    install_command: str
    test_command: str
    environment_variables: Dict[str, str] = Field(default_factory=dict)
    exposed_ports: List[int] = Field(default_factory=list)


class HistoricalCommitCandidate(BaseModel):
    commit_hash: str
    parent_hash: str
    author: str
    message: str
    committed_at: str
    files_changed_count: int
    source_files: List[str] = Field(default_factory=list)
    test_files: List[str] = Field(default_factory=list)
    reference_patch: str
    test_patch: str
    ast_diffs: List[ASTDiff] = Field(default_factory=list)
    heuristic_score: float = 1.0
