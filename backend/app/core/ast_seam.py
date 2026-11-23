"""Track B: AST Frontier Seam Synthesizer.

Deterministically detects architectural extension points (abstract interfaces,
stubbed route registries, and strategy patterns) for shallow-history repositories.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional, Set
import uuid

from app.core.tree_sitter_engine import TreeSitterEngine
from app.schemas.repo import (
    ASTCallEdge,
    ASTSymbol,
    ASTSymbolType,
    FrontierSeam,
    SeamType,
    SupportedLanguage,
)


class ASTSeamSynthesizer:
    """Discovers architectural frontier seams and extension points via static AST analysis."""

    def __init__(self, tree_sitter_engine: Optional[TreeSitterEngine] = None) -> None:
        self.ts_engine = tree_sitter_engine or TreeSitterEngine()

    def discover_seams_in_repository(
        self,
        repo_path: str,
        exclude_dirs: Optional[Set[str]] = None,
    ) -> List[FrontierSeam]:
        """Traverse codebase and return all candidate frontier seams."""
        if not os.path.isdir(repo_path):
            raise FileNotFoundError(f"Repository directory does not exist: {repo_path}")

        ignored_dirs = exclude_dirs or {
            ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
            "dist", "build", "target", ".idea", ".vscode",
        }

        discovered_seams: List[FrontierSeam] = []
        all_call_edges: List[ASTCallEdge] = []
        file_symbols: Dict[str, List[ASTSymbol]] = {}

        # First pass: Parse all source files and extract symbols + call edges
        for root, dirs, files in os.walk(repo_path):
            dirs[:] = [d for d in dirs if d not in ignored_dirs and not d.startswith(".")]

            for file in files:
                rel_path = os.path.relpath(os.path.join(root, file), repo_path).replace("\\", "/")
                lang = self.ts_engine.detect_language_from_path(rel_path)

                if lang in (SupportedLanguage.PYTHON, SupportedLanguage.TYPESCRIPT, SupportedLanguage.JAVASCRIPT):
                    full_path = os.path.join(root, file)
                    try:
                        with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                            code = f.read()
                    except Exception:
                        continue

                    symbols = self.ts_engine.extract_symbols(code, lang, rel_path)
                    file_symbols[rel_path] = symbols

                    edges = self.ts_engine.extract_call_edges(code, lang, rel_path)
                    all_call_edges.extend(edges)

                    # Detect seams directly within this file
                    seams = self._analyze_file_for_seams(rel_path, code, lang, symbols)
                    discovered_seams.extend(seams)

        # Second pass: Associate call graph callers with seams
        callee_to_callers: Dict[str, Set[str]] = {}
        for edge in all_call_edges:
            callee_to_callers.setdefault(edge.callee, set()).add(f"{edge.caller} ({edge.file_path}:{edge.line_number})")

        for seam in discovered_seams:
            target_short_name = seam.target_symbol.split(".")[-1]
            if target_short_name in callee_to_callers:
                seam.existing_callers = sorted(list(callee_to_callers[target_short_name]))

        return discovered_seams

    def _analyze_file_for_seams(
        self,
        rel_path: str,
        code: str,
        language: SupportedLanguage,
        symbols: List[ASTSymbol],
    ) -> List[FrontierSeam]:
        """Analyze a single file for abstract interfaces, stubbed routes, and strategy patterns."""
        seams: List[FrontierSeam] = []
        unimplemented_markers = self.ts_engine.find_unimplemented_markers(code, language)
        marker_lines = {line for line, _ in unimplemented_markers}

        for sym in symbols:
            # 1. Abstract Base Class / Interface Seam
            if sym.is_abstract or sym.symbol_type == ASTSymbolType.INTERFACE:
                seams.append(
                    FrontierSeam(
                        seam_id=f"seam-abc-{uuid.uuid4().hex[:8]}",
                        seam_type=SeamType.ABSTRACT_INTERFACE,
                        file_path=rel_path,
                        target_symbol=sym.name,
                        target_type=sym.symbol_type,
                        signature=f"{sym.name}({', '.join(sym.parameters)})",
                        docstring=sym.docstring,
                        description=(
                            f"Abstract contract '{sym.name}' in {rel_path}. "
                            "Requires implementing concrete subclasses satisfying all declared methods."
                        ),
                        proposed_contract={
                            "symbol": sym.name,
                            "type": "interface",
                            "parameters": sym.parameters,
                        },
                    )
                )

            # 2. Stubbed Route Handler or Method with NotImplemented / pass / TODO
            is_stubbed = any(sym.start_line <= m_line <= sym.end_line for m_line in marker_lines)
            is_route = any("app." in dec or "router." in dec for dec in sym.decorators)

            if is_route and is_stubbed:
                seams.append(
                    FrontierSeam(
                        seam_id=f"seam-route-{uuid.uuid4().hex[:8]}",
                        seam_type=SeamType.ROUTE_REGISTRY,
                        file_path=rel_path,
                        target_symbol=sym.name,
                        target_type=sym.symbol_type,
                        signature=f"{sym.name}({', '.join(sym.parameters)})" + (f" -> {sym.return_type}" if sym.return_type else ""),
                        docstring=sym.docstring,
                        description=(
                            f"Stubbed endpoint handler '{sym.name}' in {rel_path} with decorator(s) {sym.decorators}. "
                            "Currently unfulfilled or returning a placeholder."
                        ),
                        proposed_contract={
                            "endpoint": sym.name,
                            "decorators": sym.decorators,
                            "parameters": sym.parameters,
                            "return_type": sym.return_type,
                        },
                    )
                )
            elif is_stubbed and sym.symbol_type in (ASTSymbolType.FUNCTION, ASTSymbolType.METHOD):
                seams.append(
                    FrontierSeam(
                        seam_id=f"seam-hook-{uuid.uuid4().hex[:8]}",
                        seam_type=SeamType.LEAF_HOOK,
                        file_path=rel_path,
                        target_symbol=sym.name,
                        target_type=sym.symbol_type,
                        signature=f"{sym.name}({', '.join(sym.parameters)})" + (f" -> {sym.return_type}" if sym.return_type else ""),
                        docstring=sym.docstring,
                        description=(
                            f"Unimplemented function or method '{sym.name}' in {rel_path}. "
                            "Contains pass, TODO, or NotImplementedError."
                        ),
                        proposed_contract={
                            "symbol": sym.name,
                            "parameters": sym.parameters,
                            "return_type": sym.return_type,
                        },
                    )
                )

        return seams

    # Convenience alias
    discover_frontier_seams = discover_seams_in_repository
