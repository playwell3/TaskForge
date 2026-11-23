"""Pydantic schemas for the 4-Gate Verifier state machine and mutation engine."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.schemas.task import (
    AmbiguityAudit,
    GateAudit,
    GateStatus,
    HarborLintAudit,
    MutantAudit,
    TaskCandidate,
    ValidationEvidence,
)


class VerifierGate(str, Enum):
    INITIALIZED = "INITIALIZED"
    BASE_GREEN = "BASE_GREEN"
    TEST_RED = "TEST_RED"
    GOLD_GREEN = "GOLD_GREEN"
    MUTANT_RED = "MUTANT_RED"
    AMBIGUITY_CHECK = "AMBIGUITY_CHECK"
    HITL_APPROVAL = "HITL_APPROVAL"
    EXPORTED = "EXPORTED"
    REJECTED = "REJECTED"


class MutantType(str, Enum):
    COMPARISON_INVERT = "comparison_invert"
    BOOLEAN_INVERT = "boolean_invert"
    BOUNDARY_SHIFT = "boundary_shift"
    RETURN_NONE = "return_none"
    STATEMENT_DELETE = "statement_delete"


class ASTMutant(BaseModel):
    mutant_id: str
    mutant_type: MutantType
    file_path: str
    original_code_snippet: str = ""
    mutated_code_snippet: str = ""
    mutated_source_code: str = ""
    mutated_patch: str = ""
    line_number: int = 1
    description: str = ""
    killed: Optional[bool] = None
    verifier_log: Optional[str] = None


class VerifierState(BaseModel):
    candidate: TaskCandidate
    current_gate: VerifierGate = VerifierGate.INITIALIZED
    gate_history: List[VerifierGate] = Field(default_factory=list)
    gate_audits: Dict[str, GateAudit] = Field(default_factory=dict)
    mutants: List[ASTMutant] = Field(default_factory=list)
    mutant_audit: Optional[MutantAudit] = None
    ambiguity_audit: Optional[AmbiguityAudit] = None
    harbor_lint_audit: Optional[HarborLintAudit] = None
    is_approved: bool = False
    rejection_reason: Optional[str] = None
    validation_evidence: Optional[ValidationEvidence] = None
    execution_context: Dict[str, Any] = Field(default_factory=dict)
