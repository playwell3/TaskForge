"""Tests for Deterministic Ambiguity Linter."""
import pytest

from app.core.ambiguity_linter import AmbiguityLinter
from app.schemas.task import GateStatus


@pytest.fixture
def ambiguity_linter() -> AmbiguityLinter:
    return AmbiguityLinter()


def test_extract_test_contract_symbols(ambiguity_linter: AmbiguityLinter):
    """Test patch extraction of function calls, exceptions, and status codes."""
    test_patch = """--- a/tests/test_payment.py
+++ b/tests/test_payment.py
@@ -10,1 +10,12 @@
+def test_process_payment():
+    from app.payment import process_transaction, InvalidAccountException
+    assert process_transaction(100, "USD") == True
+    with pytest.raises(InvalidAccountException):
+        process_transaction(-50, "USD")
+    res = client.get("/checkout")
+    assert res.status_code == 404
"""
    symbols = ambiguity_linter.extract_test_contract_symbols(test_patch)

    assert "process_transaction" in symbols
    assert "InvalidAccountException" in symbols
    assert "HTTP_404" in symbols or "404" in symbols


def test_ambiguity_linter_detects_missing_symbols(ambiguity_linter: AmbiguityLinter):
    """Linter flags missing symbols when specification is incomplete."""
    instruction = """# Process Transaction Task
## Overview
Implement the process_transaction function for payments.
## Requirements
- Support USD currency.
"""
    test_patch = """--- a/tests/test_payment.py
+++ b/tests/test_payment.py
@@ -1,1 +1,6 @@
+def test_payment():
+    from app.payment import process_transaction, PaymentGatewayError
+    assert process_transaction(100) == True
+    with pytest.raises(PaymentGatewayError):
+        process_transaction(-1)
"""
    result = ambiguity_linter.lint_instruction(
        instruction_md=instruction,
        test_patch=test_patch,
        auto_patch=False,
    )

    assert result.passed is False
    assert result.audit.status == GateStatus.FAILED
    assert "PaymentGatewayError" in result.audit.missing_symbols
    assert result.audit.symbols_checked >= 2
    assert result.audit.score < 1.0


def test_ambiguity_linter_auto_patches_to_full_coverage(ambiguity_linter: AmbiguityLinter):
    """When auto_patch=True, linter patches instruction to guarantee 100% symbol coverage."""
    incomplete_instruction = """# Process Transaction Task
## Overview
Implement the payment system.
"""
    test_patch = """--- a/tests/test_payment.py
+++ b/tests/test_payment.py
@@ -1,1 +1,6 @@
+def test_payment():
+    from app.payment import execute_refund, RefundLimitExceeded
+    assert execute_refund("tx_123", 50) == True
+    with pytest.raises(RefundLimitExceeded):
+        execute_refund("tx_123", 5000)
"""
    result = ambiguity_linter.lint_instruction(
        instruction_md=incomplete_instruction,
        test_patch=test_patch,
        auto_patch=True,
    )

    assert result.passed is True
    assert result.audit.status == GateStatus.PASSED
    assert result.audit.score == 1.0
    assert len(result.audit.missing_symbols) == 0
    assert result.audit.auto_patched is True
    assert "execute_refund" in result.patched_instruction
    assert "RefundLimitExceeded" in result.patched_instruction


def test_ambiguity_linter_clean_spec_passes_without_patching(ambiguity_linter: AmbiguityLinter):
    """A complete specification mentioning all test symbols passes with score 1.0."""
    complete_instruction = """# Payment Refund Feature
## Overview
Implement `execute_refund` for processing customer refunds.
## Requirements
- `execute_refund(tx_id: str, amount: float) -> bool`
- Raise `RefundLimitExceeded` when refund amount exceeds allowed maximum.
"""
    test_patch = """--- a/tests/test_payment.py
+++ b/tests/test_payment.py
@@ -1,1 +1,4 @@
+def test_refund():
+    assert execute_refund("tx_1", 10) == True
"""
    result = ambiguity_linter.lint_instruction(
        instruction_md=complete_instruction,
        test_patch=test_patch,
        auto_patch=True,
    )

    assert result.passed is True
    assert result.audit.score == 1.0
    assert result.audit.auto_patched is False
    assert result.audit.missing_symbols == []
