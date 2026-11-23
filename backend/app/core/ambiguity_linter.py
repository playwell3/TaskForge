"""Deterministic Ambiguity Linter.

Cross-references AST-extracted symbols, classes, exceptions, status codes,
and boundary values asserted in test_patch against instruction.md to guarantee
100% symbol specification and eliminate underspecified benchmark tasks.
"""
from __future__ import annotations

import re
from typing import List, Optional, Set, Tuple
from pydantic import BaseModel, Field

from app.ai.llm_client import LLMClient
from app.schemas.task import AmbiguityAudit, GateStatus


class AmbiguityError(Exception):
    """Raised when instruction.md fails ambiguity linting and auto-patching is disabled."""
    pass


class AmbiguityResult(BaseModel):
    """Result of an ambiguity linting check."""
    passed: bool
    audit: AmbiguityAudit
    patched_instruction: Optional[str] = None


class AmbiguityLinter:
    """Deterministic instruction specification ambiguity auditor and patcher."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.llm_client = llm_client or LLMClient()

    def extract_test_contract_symbols(self, test_patch: str) -> List[str]:
        """Extract all asserted symbols, exceptions, method calls, and status codes from test_patch."""
        if not test_patch:
            return []

        symbols: Set[str] = set()

        # Regular expressions for assertions, raises, calls, and status codes
        call_pattern = re.compile(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(")
        raises_pattern = re.compile(r"(?:raises|toThrow|instanceof)\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)")
        status_pattern = re.compile(r"status(?:_code)?\s*==\s*(\d{3})")
        assert_pattern = re.compile(r"assert\s+([a-zA-Z_][a-zA-Z0-9_]*)")
        exception_pattern = re.compile(r"except\s+([a-zA-Z_][a-zA-Z0-9_]*)")

        ignored_keywords = {
            "def", "class", "return", "if", "for", "while", "import", "from",
            "assert", "print", "len", "range", "isinstance", "type", "str", "int",
            "float", "bool", "list", "dict", "set", "tuple", "test", "pytest",
            "expect", "describe", "it", "setUp", "tearDown", "self", "cls",
            "True", "False", "None", "async", "await", "with", "as", "pass",
            "super", "repr", "dir", "help", "open", "round", "abs", "min", "max"
        }

        for line in test_patch.splitlines():
            # Only inspect added or modified test lines
            if not line.startswith("+") or line.startswith("+++"):
                continue

            for err in raises_pattern.findall(line):
                if err not in ignored_keywords and not err.startswith("test_"):
                    symbols.add(err)

            for exc in exception_pattern.findall(line):
                if exc not in ignored_keywords:
                    symbols.add(exc)

            for code in status_pattern.findall(line):
                symbols.add(f"HTTP_{code}")
                symbols.add(code)

            for call in call_pattern.findall(line):
                if (
                    call not in ignored_keywords
                    and not call.startswith("test_")
                    and len(call) > 2
                ):
                    symbols.add(call)

            for a in assert_pattern.findall(line):
                if (
                    a not in ignored_keywords
                    and not a.startswith("test_")
                    and len(a) > 2
                ):
                    symbols.add(a)

        return sorted(list(symbols))

    def lint_instruction(
        self,
        instruction_md: str,
        test_patch: str,
        target_symbols: Optional[List[str]] = None,
        auto_patch: bool = True,
        threshold: float = 1.0,
    ) -> AmbiguityResult:
        """Lint instruction.md for mention of all required test symbols, optionally auto-patching."""
        contract_symbols = target_symbols or self.extract_test_contract_symbols(test_patch)

        if not contract_symbols:
            # Nothing to enforce
            audit = AmbiguityAudit(
                status=GateStatus.PASSED,
                score=1.0,
                symbols_checked=0,
                symbols_found=0,
                missing_symbols=[],
                auto_patched=False,
            )
            return AmbiguityResult(passed=True, audit=audit, patched_instruction=instruction_md)

        # Check presence of each symbol in instruction_md (word boundary or code span)
        found_symbols: List[str] = []
        missing_symbols: List[str] = []

        for sym in contract_symbols:
            # Match symbol as word or within backticks
            pattern = re.compile(rf"(?:\b|`){re.escape(sym)}(?:\b|`)")
            if pattern.search(instruction_md):
                found_symbols.append(sym)
            else:
                missing_symbols.append(sym)

        score = len(found_symbols) / len(contract_symbols)
        passed = score >= threshold and len(missing_symbols) == 0

        # Auto-patch if enabled and discrepancies exist
        patched_md: Optional[str] = None
        was_patched = False

        if not passed and auto_patch:
            patched_md = self.llm_client.patch_instruction(instruction_md, missing_symbols)
            # Re-verify patched instruction
            recheck_missing = []
            recheck_found = []
            for sym in contract_symbols:
                pattern = re.compile(rf"(?:\b|`){re.escape(sym)}(?:\b|`)")
                if pattern.search(patched_md):
                    recheck_found.append(sym)
                else:
                    recheck_missing.append(sym)

            recheck_score = len(recheck_found) / len(contract_symbols)
            was_patched = True
            passed = recheck_score >= threshold
            score = recheck_score
            missing_symbols = recheck_missing
            found_symbols = recheck_found

        audit = AmbiguityAudit(
            status=GateStatus.PASSED if passed else GateStatus.FAILED,
            score=round(score, 2),
            symbols_checked=len(contract_symbols),
            symbols_found=len(found_symbols),
            missing_symbols=missing_symbols,
            auto_patched=was_patched,
            patched_instruction=patched_md if was_patched else None,
        )

        return AmbiguityResult(
            passed=passed,
            audit=audit,
            patched_instruction=patched_md or instruction_md,
        )
