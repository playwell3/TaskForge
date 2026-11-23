"""Polyglot Tree-sitter AST parser and static analysis engine."""
from __future__ import annotations

import difflib
from typing import Dict, List, Optional, Set, Tuple

import tree_sitter
from tree_sitter import Language, Node, Parser
import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript

from app.schemas.repo import (
    ASTCallEdge,
    ASTDiff,
    ASTSymbol,
    ASTSymbolType,
    SupportedLanguage,
)


class TreeSitterEngine:
    """Polyglot AST analyzer leveraging Tree-sitter for deterministic parsing."""

    def __init__(self) -> None:
        self._languages: Dict[SupportedLanguage, Language] = {
            SupportedLanguage.PYTHON: Language(tree_sitter_python.language()),
            SupportedLanguage.JAVASCRIPT: Language(tree_sitter_javascript.language()),
            SupportedLanguage.TYPESCRIPT: Language(tree_sitter_typescript.language_typescript()),
        }
        self._parsers: Dict[SupportedLanguage, Parser] = {
            lang: Parser(lang_obj) for lang, lang_obj in self._languages.items()
        }

    def detect_language_from_path(self, file_path: str) -> SupportedLanguage:
        """Infer programming language from file extension."""
        lowered = file_path.lower()
        if lowered.endswith(".py"):
            return SupportedLanguage.PYTHON
        if lowered.endswith((".ts", ".tsx")):
            return SupportedLanguage.TYPESCRIPT
        if lowered.endswith((".js", ".jsx", ".mjs", ".cjs")):
            return SupportedLanguage.JAVASCRIPT
        if lowered.endswith(".rs"):
            return SupportedLanguage.RUST
        if lowered.endswith(".go"):
            return SupportedLanguage.GO
        if lowered.endswith(("dockerfile", ".dockerfile")) or "dockerfile" in lowered:
            return SupportedLanguage.DOCKER
        return SupportedLanguage.UNKNOWN

    def parse_code(self, code: str, language: SupportedLanguage) -> Optional[tree_sitter.Tree]:
        """Parse source code into a Tree-sitter syntax tree."""
        parser = self._parsers.get(language)
        if not parser:
            return None
        return parser.parse(code.encode("utf-8"))

    def extract_symbols(
        self,
        code: str,
        language: SupportedLanguage,
        file_path: str = "",
    ) -> List[ASTSymbol]:
        """Extract functions, classes, interfaces, and methods with signatures."""
        tree = self.parse_code(code, language)
        if not tree:
            return []

        symbols: List[ASTSymbol] = []
        source_bytes = code.encode("utf-8")

        if language == SupportedLanguage.PYTHON:
            self._extract_python_symbols(tree.root_node, source_bytes, file_path, symbols)
        elif language in (SupportedLanguage.JAVASCRIPT, SupportedLanguage.TYPESCRIPT):
            self._extract_js_ts_symbols(tree.root_node, source_bytes, file_path, symbols)

        return symbols

    def _extract_python_symbols(
        self,
        root_node: Node,
        source_bytes: bytes,
        file_path: str,
        out_symbols: List[ASTSymbol],
    ) -> None:
        """Walk Python AST nodes to extract functions, classes, and methods."""
        def get_node_text(node: Optional[Node]) -> str:
            if not node:
                return ""
            return source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace")

        def walk(node: Node, parent_class: Optional[str] = None) -> None:
            # Check decorator lines preceding functions/classes
            decorators: List[str] = []
            if node.type in ("function_definition", "async_function_definition", "class_definition"):
                prev = node.prev_sibling
                while prev and prev.type == "decorator":
                    decorators.insert(0, get_node_text(prev).strip())
                    prev = prev.prev_sibling

            if node.type in ("function_definition", "async_function_definition"):
                name_node = node.child_by_field_name("name")
                name = get_node_text(name_node)
                is_async = node.type == "async_function_definition" or any(c.type == "async" for c in node.children)

                # Extract parameters
                params_node = node.child_by_field_name("parameters")
                params: List[str] = []
                if params_node:
                    for child in params_node.children:
                        if child.type in ("identifier", "default_parameter", "typed_parameter", "typed_default_parameter"):
                            params.append(get_node_text(child).strip())

                # Return type
                ret_node = node.child_by_field_name("return_type")
                return_type = get_node_text(ret_node).replace("->", "").strip() if ret_node else None

                # Docstring
                docstring: Optional[str] = None
                body_node = node.child_by_field_name("body")
                if body_node and body_node.children:
                    first_stmt = body_node.children[0]
                    if first_stmt.type == "expression_statement" and first_stmt.children:
                        expr = first_stmt.children[0]
                        if expr.type == "string":
                            docstring = get_node_text(expr).strip("\"'")

                is_abstract = any("abstractmethod" in dec for dec in decorators)
                sym_type = ASTSymbolType.METHOD if parent_class else ASTSymbolType.FUNCTION
                full_name = f"{parent_class}.{name}" if parent_class else name

                out_symbols.append(
                    ASTSymbol(
                        name=full_name,
                        symbol_type=sym_type,
                        file_path=file_path,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        parameters=params,
                        return_type=return_type,
                        docstring=docstring,
                        is_async=is_async,
                        is_abstract=is_abstract,
                        decorators=decorators,
                    )
                )

            elif node.type == "class_definition":
                name_node = node.child_by_field_name("name")
                name = get_node_text(name_node)

                # Base classes / superclasses
                bases_node = node.child_by_field_name("superclasses")
                bases = get_node_text(bases_node) if bases_node else ""
                is_abstract = "ABC" in bases or any("abstract" in dec for dec in decorators)

                # Docstring
                docstring = None
                body_node = node.child_by_field_name("body")
                if body_node and body_node.children:
                    first_stmt = body_node.children[0]
                    if first_stmt.type == "expression_statement" and first_stmt.children:
                        expr = first_stmt.children[0]
                        if expr.type == "string":
                            docstring = get_node_text(expr).strip("\"'")

                out_symbols.append(
                    ASTSymbol(
                        name=name,
                        symbol_type=ASTSymbolType.CLASS,
                        file_path=file_path,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        parameters=[bases] if bases else [],
                        docstring=docstring,
                        is_abstract=is_abstract,
                        decorators=decorators,
                    )
                )

                # Walk methods inside class body
                if body_node:
                    for child in body_node.children:
                        walk(child, parent_class=name)
                return

            for child in node.children:
                walk(child, parent_class)

        walk(root_node)

    def _extract_js_ts_symbols(
        self,
        root_node: Node,
        source_bytes: bytes,
        file_path: str,
        out_symbols: List[ASTSymbol],
    ) -> None:
        """Walk JS/TS AST nodes to extract functions, classes, and interfaces."""
        def get_node_text(node: Optional[Node]) -> str:
            if not node:
                return ""
            return source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace")

        def walk(node: Node, parent_class: Optional[str] = None) -> None:
            if node.type in ("function_declaration", "method_definition"):
                name_node = node.child_by_field_name("name")
                name = get_node_text(name_node)
                is_async = any(c.type == "async" for c in node.children)

                params_node = node.child_by_field_name("parameters")
                params: List[str] = []
                if params_node:
                    for child in params_node.children:
                        if child.type in ("identifier", "required_parameter", "optional_parameter"):
                            params.append(get_node_text(child).strip())

                ret_node = node.child_by_field_name("return_type")
                return_type = get_node_text(ret_node).replace(":", "").strip() if ret_node else None

                sym_type = ASTSymbolType.METHOD if parent_class else ASTSymbolType.FUNCTION
                full_name = f"{parent_class}.{name}" if parent_class else name

                out_symbols.append(
                    ASTSymbol(
                        name=full_name,
                        symbol_type=sym_type,
                        file_path=file_path,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        parameters=params,
                        return_type=return_type,
                        is_async=is_async,
                    )
                )
            elif node.type == "interface_declaration":
                name_node = node.child_by_field_name("name")
                name = get_node_text(name_node)
                out_symbols.append(
                    ASTSymbol(
                        name=name,
                        symbol_type=ASTSymbolType.INTERFACE,
                        file_path=file_path,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        is_abstract=True,
                    )
                )
            elif node.type == "class_declaration":
                name_node = node.child_by_field_name("name")
                name = get_node_text(name_node)
                out_symbols.append(
                    ASTSymbol(
                        name=name,
                        symbol_type=ASTSymbolType.CLASS,
                        file_path=file_path,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                    )
                )
                body_node = node.child_by_field_name("body")
                if body_node:
                    for child in body_node.children:
                        walk(child, parent_class=name)
                return

            for child in node.children:
                walk(child, parent_class)

        walk(root_node)

    def extract_call_edges(
        self,
        code: str,
        language: SupportedLanguage,
        file_path: str = "",
    ) -> List[ASTCallEdge]:
        """Extract caller -> callee call-graph relationships."""
        tree = self.parse_code(code, language)
        if not tree:
            return []

        edges: List[ASTCallEdge] = []
        source_bytes = code.encode("utf-8")

        def get_node_text(node: Optional[Node]) -> str:
            if not node:
                return ""
            return source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace")

        def walk(node: Node, current_caller: str = "global") -> None:
            caller_name = current_caller
            if node.type in ("function_definition", "async_function_definition", "function_declaration"):
                name_node = node.child_by_field_name("name")
                if name_node:
                    caller_name = get_node_text(name_node)

            if node.type in ("call", "call_expression"):
                func_node = node.child_by_field_name("function")
                if func_node:
                    callee_name = get_node_text(func_node).strip()
                    # Clean chained call references e.g. self.do_x -> do_x
                    if "." in callee_name:
                        callee_name = callee_name.split(".")[-1]
                    edges.append(
                        ASTCallEdge(
                            caller=caller_name,
                            callee=callee_name,
                            file_path=file_path,
                            line_number=node.start_point[0] + 1,
                        )
                    )

            for child in node.children:
                walk(child, caller_name)

        walk(tree.root_node)
        return edges

    def compute_ast_diff(
        self,
        old_code: str,
        new_code: str,
        language: SupportedLanguage,
        file_path: str = "",
    ) -> ASTDiff:
        """Compute semantic AST diff between original and modified code versions."""
        old_symbols = {s.name: s for s in self.extract_symbols(old_code, language, file_path)}
        new_symbols = {s.name: s for s in self.extract_symbols(new_code, language, file_path)}

        added_symbols: List[ASTSymbol] = []
        removed_symbols: List[ASTSymbol] = []
        modified_symbols: List[ASTSymbol] = []

        for name, sym in new_symbols.items():
            if name not in old_symbols:
                added_symbols.append(sym)
            else:
                old_sym = old_symbols[name]
                if (
                    old_sym.parameters != sym.parameters
                    or old_sym.return_type != sym.return_type
                    or old_sym.is_async != sym.is_async
                ):
                    modified_symbols.append(sym)

        for name, sym in old_symbols.items():
            if name not in new_symbols:
                removed_symbols.append(sym)

        # Line diff counting
        diff = list(difflib.ndiff(old_code.splitlines(), new_code.splitlines()))
        added_lines = sum(1 for line in diff if line.startswith("+ "))
        removed_lines = sum(1 for line in diff if line.startswith("- "))

        return ASTDiff(
            file_path=file_path,
            language=language,
            added_symbols=added_symbols,
            modified_symbols=modified_symbols,
            removed_symbols=removed_symbols,
            added_lines_count=added_lines,
            removed_lines_count=removed_lines,
        )

    def find_unimplemented_markers(
        self,
        code: str,
        language: SupportedLanguage,
    ) -> List[Tuple[int, str]]:
        """Identify line numbers with stubbed implementations like NotImplementedError, pass, TODO."""
        tree = self.parse_code(code, language)
        if not tree:
            return []

        markers: List[Tuple[int, str]] = []
        source_bytes = code.encode("utf-8")

        def walk(node: Node) -> None:
            text = source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace")
            if "NotImplementedError" in text or "TODO" in text or "501" in text:
                markers.append((node.start_point[0] + 1, text.strip()))
            elif node.type == "pass_statement":
                markers.append((node.start_point[0] + 1, "pass"))

            for child in node.children:
                walk(child)

        walk(tree.root_node)
        return markers
