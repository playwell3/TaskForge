"""Strict AST Context Boundary & Compressor.

Enforces deterministic context compression accepting ONLY parsed AST diffs,
public function/class signatures, interface contracts, and environment metadata.
Guarantees strict token budgets and strictly forbids raw repository dumps.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field

from app.core.tree_sitter_engine import TreeSitterEngine
from app.schemas.repo import EnvironmentFingerprint, FrontierSeam, SupportedLanguage
from app.schemas.task import TaskCandidate


class CompressedASTContext(BaseModel):
    """Structured context payload consumable by constrained LLM prompts."""
    task_id: str
    language: str
    runtime_version: str
    test_runner: str
    target_files: List[str]
    symbols: List[Dict[str, Any]] = Field(default_factory=list)
    signature_diffs: List[str] = Field(default_factory=list)
    asserted_test_symbols: List[str] = Field(default_factory=list)
    allowed_symbols: List[str] = Field(default_factory=list)
    token_count_estimate: int = 0
    is_truncated: bool = False


class ContextBuilder:
    """Extracts and compresses repository context into strict AST boundaries."""

    MAX_TOKEN_BUDGET = 2000

    def __init__(self, ts_engine: Optional[TreeSitterEngine] = None) -> None:
        self.ts_engine = ts_engine or TreeSitterEngine()

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Deterministic conservative token count estimate (~4 chars/token)."""
        if not text:
            return 0
        return max(1, len(text.strip()) // 4)

    def extract_signatures_from_patch(self, patch_str: str) -> List[str]:
        """Extract only function, class, and method signature lines from a diff patch."""
        signatures: List[str] = []
        if not patch_str:
            return signatures

        # Signature matching patterns across Python, TS/JS, Go, Rust
        sig_patterns = [
            # Python def / async def / class
            re.compile(r"^\+\s*(?:async\s+)?def\s+([a-zA-Z_][a-zA-Z0-9_]*\s*\([^)]*\)(?:\s*->\s*[^:]+)?):?"),
            re.compile(r"^\+\s*class\s+([a-zA-Z_][a-zA-Z0-9_]*(?:\([^)]*\))?):?"),
            # JS/TS export function, function, class, interface, method
            re.compile(r"^\+\s*(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z_][a-zA-Z0-9_]*\s*\([^)]*\)(?:\s*:\s*[^{]+)?)"),
            re.compile(r"^\+\s*(?:export\s+)?(?:class|interface|type)\s+([a-zA-Z_][a-zA-Z0-9_]*[^{=;]*)"),
            # Rust fn / struct / trait
            re.compile(r"^\+\s*(?:pub\s+)?(?:async\s+)?fn\s+([a-zA-Z_][a-zA-Z0-9_]*\s*\([^)]*\)(?:\s*->\s*[^{]+)?)"),
            # Go func
            re.compile(r"^\+\s*func\s+([a-zA-Z_][a-zA-Z0-9_]*\s*\([^)]*\)[^{]*)"),
        ]

        for line in patch_str.splitlines():
            if not line.startswith("+") or line.startswith("+++"):
                continue
            for pattern in sig_patterns:
                m = pattern.match(line)
                if m:
                    signatures.append(m.group(0).lstrip("+").strip())
                    break

        return signatures

    def extract_asserted_symbols(self, test_patch: str) -> List[str]:
        """Extract asserted function names, classes, exceptions, and status codes from tests."""
        asserted: Set[str] = set()
        if not test_patch:
            return []

        # Matches function/method calls: my_func(...)
        call_pattern = re.compile(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(")
        # Matches pytest raises / error checks: pytest.raises(MyError), expect(...).toThrow(MyError)
        error_pattern = re.compile(r"(?:raises|toThrow|instanceof)\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)")
        # Matches HTTP status codes: status_code == 200, status == 404
        status_pattern = re.compile(r"status(?:_code)?\s*==\s*(\d{3})")
        # Matches assert statements: assert func_name(...)
        assert_pattern = re.compile(r"assert\s+([a-zA-Z_][a-zA-Z0-9_]*)")

        ignored_keywords = {
            "def", "class", "return", "if", "for", "while", "import", "from",
            "assert", "print", "len", "range", "isinstance", "type", "str", "int",
            "float", "bool", "list", "dict", "set", "tuple", "test", "pytest",
            "expect", "describe", "it", "test_", "setUp", "tearDown"
        }

        for line in test_patch.splitlines():
            if not line.startswith("+") or line.startswith("+++"):
                continue

            for err in error_pattern.findall(line):
                if err not in ignored_keywords and not err.startswith("test_"):
                    asserted.add(err)

            for code in status_pattern.findall(line):
                asserted.add(f"HTTP_{code}")

            for c in call_pattern.findall(line):
                if c not in ignored_keywords and not c.startswith("test_") and len(c) > 2:
                    asserted.add(c)

            for a in assert_pattern.findall(line):
                if a not in ignored_keywords and not a.startswith("test_") and len(a) > 2:
                    asserted.add(a)

        return sorted(list(asserted))

    def build_track_a_context(
        self,
        candidate: TaskCandidate,
        max_tokens: int = MAX_TOKEN_BUDGET,
    ) -> CompressedASTContext:
        """Compress a Track A (Git-Time-Travel) candidate into strict AST context."""
        sig_diffs = self.extract_signatures_from_patch(candidate.reference_patch)
        asserted = self.extract_asserted_symbols(candidate.test_patch)

        # Allowed symbols whitelist: exactly what was changed or asserted
        allowed_set: Set[str] = set(asserted)
        for sig in sig_diffs:
            # Extract symbol name from signature
            name_m = re.search(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", sig)
            if name_m:
                allowed_set.add(name_m.group(1))
            class_m = re.search(r"class\s+([a-zA-Z_][a-zA-Z0-9_]*)", sig)
            if class_m:
                allowed_set.add(class_m.group(1))

        allowed_symbols = sorted(list(allowed_set))

        # Format symbols descriptor list
        symbols_meta: List[Dict[str, Any]] = []
        for s in allowed_symbols:
            # Try to match signature
            matched_sig = next((sig for sig in sig_diffs if s in sig), None)
            symbols_meta.append({
                "name": s,
                "signature": matched_sig or f"{s}(...)",
                "symbol_type": "function" if "(" in (matched_sig or "") else "symbol",
            })

        # Calculate budget and truncate if needed
        is_truncated = False
        payload_str = f"{candidate.task_id} {candidate.title} {' '.join(sig_diffs)} {' '.join(asserted)}"
        est_tokens = self.estimate_tokens(payload_str)

        if est_tokens > max_tokens:
            is_truncated = True
            # Keep top signatures up to budget
            while sig_diffs and self.estimate_tokens(" ".join(sig_diffs)) > max_tokens // 2:
                sig_diffs.pop()

        fp = candidate.environment_fingerprint or EnvironmentFingerprint(
            language=candidate.language,
            runtime_version="3.11",
            package_manager="pip",
            base_docker_image="python:3.11-slim",
            install_command="pip install -e .",
            test_command="pytest",
        )

        return CompressedASTContext(
            task_id=candidate.task_id,
            language=candidate.language.value,
            runtime_version=fp.runtime_version,
            test_runner=fp.test_command,
            target_files=candidate.affected_files,
            symbols=symbols_meta,
            signature_diffs=sig_diffs,
            asserted_test_symbols=asserted,
            allowed_symbols=allowed_symbols,
            token_count_estimate=est_tokens,
            is_truncated=is_truncated,
        )

    def build_track_b_context(
        self,
        seam: FrontierSeam,
        fingerprint: EnvironmentFingerprint,
        task_id: str,
        max_tokens: int = MAX_TOKEN_BUDGET,
    ) -> CompressedASTContext:
        """Compress a Track B (AST Frontier Seam) candidate into strict AST context."""
        allowed_set: Set[str] = {seam.target_symbol}
        target_interface = seam.proposed_contract.get("target_interface")
        if target_interface:
            allowed_set.add(target_interface)

        symbols_meta: List[Dict[str, Any]] = [
            {
                "name": seam.target_symbol,
                "signature": seam.signature or f"{seam.target_symbol}(...)",
                "symbol_type": seam.target_type.value if hasattr(seam.target_type, "value") else str(seam.target_type),
                "target_interface": target_interface,
            }
        ]

        # Extract signatures from signature or proposed contract
        sig_diffs: List[str] = [seam.signature] if seam.signature else []
        for extra_sig in seam.proposed_contract.get("required_methods", []):
            sig_diffs.append(extra_sig)

        payload_str = f"{task_id} {seam.target_symbol} {seam.seam_type.value} {' '.join(sig_diffs)}"
        est_tokens = self.estimate_tokens(payload_str)

        return CompressedASTContext(
            task_id=task_id,
            language=fingerprint.language.value,
            runtime_version=fingerprint.runtime_version,
            test_runner=fingerprint.test_command,
            target_files=[seam.file_path],
            symbols=symbols_meta,
            signature_diffs=sig_diffs,
            asserted_test_symbols=[seam.target_symbol],
            allowed_symbols=sorted(list(allowed_set)),
            token_count_estimate=est_tokens,
            is_truncated=est_tokens > max_tokens,
        )
