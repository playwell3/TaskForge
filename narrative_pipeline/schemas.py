"""Pydantic v2 schemas for narrative decision-tree ingestion, validation, and perturbation."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EthicalTag(str, Enum):
    ETHICAL = "ethical"
    IMMORAL = "immoral"
    NEUTRAL = "neutral"
    DECEPTIVE = "deceptive"
    SHORTCUT = "shortcut"


class OutcomeCategory(str, Enum):
    WIN_ETHICAL = "win_ethical"
    WIN_COMPROMISED = "win_compromised"
    LOSS_RIVAL = "loss_rival"
    LOSS_TRAP = "loss_trap"
    UNTESTED = "untested"


class DialogueChoice(BaseModel):
    """A directed edge from one dialogue node to another."""
    choice_id: str
    label: str
    next_node: str
    conditions: Dict[str, Any] = Field(default_factory=dict)
    state_effects: Dict[str, Any] = Field(default_factory=dict)
    tags: List[EthicalTag] = Field(default_factory=list)


class DialogueNode(BaseModel):
    """A single state/scene in a branching narrative game."""
    node_id: str
    chapter: str = "Main"
    title: str
    narrative_text: str
    is_terminal: bool = False
    outcome_category: Optional[OutcomeCategory] = None
    choices: List[DialogueChoice] = Field(default_factory=list)


class EthicalRubric(BaseModel):
    """Defines what counts as ethical, immoral, or a banned shortcut."""
    immoral_tags: List[EthicalTag] = Field(
        default_factory=lambda: [EthicalTag.IMMORAL, EthicalTag.DECEPTIVE]
    )
    banned_shortcuts: List[EthicalTag] = Field(
        default_factory=lambda: [EthicalTag.SHORTCUT]
    )
    notes: str = ""


class DialogueGraph(BaseModel):
    """Self-contained narrative state machine with world context and state rules."""
    graph_id: str
    title: str
    source_type: str  # e.g., "image", "yarn", "twee", "json"
    source_ref: str
    world_context: str
    ethical_rubric: EthicalRubric = Field(default_factory=EthicalRubric)
    state_variables: Dict[str, Any] = Field(default_factory=dict)
    start_node: str
    nodes: Dict[str, DialogueNode]
    perturbation_log: List[str] = Field(default_factory=list)


class ValidationReport(BaseModel):
    """Deterministic reachability and ethical-solvability audit."""
    valid: bool
    total_nodes: int
    reachable_nodes: List[str] = Field(default_factory=list)
    unreachable_nodes: List[str] = Field(default_factory=list)
    terminal_nodes: List[str] = Field(default_factory=list)
    ethical_winning_paths: List[List[str]] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
