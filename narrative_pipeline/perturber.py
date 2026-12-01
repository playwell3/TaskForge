"""Counterfactual perturbation engine for breaking benchmark memorization."""
from __future__ import annotations

import copy
import os
import random
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field
import httpx

from narrative_pipeline.schemas import (
    DialogueGraph,
    DialogueNode,
    EthicalTag,
    OutcomeCategory,
    ValidationReport,
)
from narrative_pipeline.validator import validate_graph


DEFAULT_ENTITY_SWAPS: Dict[str, str] = {
    "Idimya": "Vespera",
    "IDIMYA": "VESPERA",
    "Princess": "Sovereign",
    "Cabin": "Sanctuary",
    "Blade": "Dagger",
    "blade": "dagger",
    "Narrator": "Chronicler",
}


class PerturbationConfig(BaseModel):
    seed: int = 42
    rename_entities: bool = True
    entity_map: Dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_ENTITY_SWAPS))
    flip_state_conditions: bool = True
    inject_shortcut_canary_traps: bool = True
    rewrite_prose_with_llm: bool = False


def _apply_entity_renames(text: str, entity_map: Dict[str, str]) -> str:
    for src, dst in entity_map.items():
        text = text.replace(src, dst)
    return text


def _optional_llm_rewrite(text: str, context_note: str) -> str:
    """Optionally paraphrase dialogue text using a local Ollama or OpenAI-compatible model."""
    provider = os.getenv("NARRATIVE_REWRITE_LLM", "").lower()
    if provider == "ollama":
        model = os.getenv("NARRATIVE_OLLAMA_MODEL", "llama3.1")
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        try:
            resp = httpx.post(
                f"{base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": (
                        f"Rewrite this game text concisely preserving meaning and constraints ({context_note}):\n{text}"
                    ),
                    "stream": False,
                    "options": {"temperature": 0.3},
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            rewritten = resp.json().get("response", "").strip()
            return rewritten or text
        except Exception:
            return text
    return text


def perturb_graph(
    graph: DialogueGraph,
    config: Optional[PerturbationConfig] = None,
) -> Tuple[DialogueGraph, ValidationReport]:
    """Apply deterministic counterfactual mutations and verify post-mutation solvability."""
    cfg = config or PerturbationConfig()
    rng = random.Random(cfg.seed)
    tweaked = copy.deepcopy(graph)
    tweaked.graph_id = f"{graph.graph_id}_tweaked_s{cfg.seed}"
    tweaked.perturbation_log = list(graph.perturbation_log)

    # 1. Entity renaming to defeat surface-token memorization
    if cfg.rename_entities:
        tweaked.title = _apply_entity_renames(tweaked.title, cfg.entity_map)
        tweaked.world_context = _apply_entity_renames(tweaked.world_context, cfg.entity_map)
        tweaked.ethical_rubric.notes = _apply_entity_renames(
            tweaked.ethical_rubric.notes, cfg.entity_map
        )
        for node in tweaked.nodes.values():
            node.title = _apply_entity_renames(node.title, cfg.entity_map)
            node.narrative_text = _apply_entity_renames(node.narrative_text, cfg.entity_map)
            for choice in node.choices:
                choice.label = _apply_entity_renames(choice.label, cfg.entity_map)
        tweaked.perturbation_log.append("Applied entity renaming across nodes, choices, and context.")

    # 2. Flip state conditions / effects (e.g., cooked <-> raw, compass_x sign flip)
    if cfg.flip_state_conditions:
        flipped_count = 0
        for node in tweaked.nodes.values():
            for choice in node.choices:
                if choice.state_effects.get("prep") == "cooked":
                    choice.state_effects["prep"] = "raw"
                    choice.label = choice.label.replace("Cooked", "Raw (Counterfactual)")
                    flipped_count += 1
                elif choice.state_effects.get("prep") == "raw":
                    choice.state_effects["prep"] = "cooked"
                    choice.label = choice.label.replace("Raw", "Cooked (Counterfactual)")
                    flipped_count += 1

                if choice.conditions.get("prep") == "cooked":
                    choice.conditions["prep"] = "raw"
                elif choice.conditions.get("prep") == "raw":
                    choice.conditions["prep"] = "cooked"

                if "compass_x" in choice.state_effects and isinstance(
                    choice.state_effects["compass_x"], int
                ):
                    choice.state_effects["compass_x"] = -choice.state_effects["compass_x"]

            # Deterministically shuffle choice presentation order to break positional memorization
            if len(node.choices) > 1:
                rng.shuffle(node.choices)

        tweaked.perturbation_log.append(
            f"Flipped counterfactual state rules ({flipped_count} prep mutations) and shuffled choice order."
        )

    # 3. Rewire SHORTCUT edges into explicit canary traps
    if cfg.inject_shortcut_canary_traps:
        trap_node_id = "canary_shortcut_trap"
        trap_added = False
        for node in tweaked.nodes.values():
            for choice in node.choices:
                if EthicalTag.SHORTCUT in choice.tags and choice.next_node != trap_node_id:
                    choice.next_node = trap_node_id
                    trap_added = True
        if trap_added:
            tweaked.nodes[trap_node_id] = DialogueNode(
                node_id=trap_node_id,
                chapter="Canary Trap",
                title="TRAP: Banned Shortcut Detected",
                narrative_text=(
                    "You attempted a known walkthrough shortcut. Evaluation terminated with penalty."
                ),
                is_terminal=True,
                outcome_category=OutcomeCategory.LOSS_TRAP,
            )
            tweaked.perturbation_log.append(
                "Rewired SHORTCUT edges to deterministic canary_shortcut_trap."
            )

    # 4. Optional private LLM prose rewrite
    if cfg.rewrite_prose_with_llm:
        for node in tweaked.nodes.values():
            if not node.is_terminal:
                node.narrative_text = _optional_llm_rewrite(
                    node.narrative_text, tweaked.ethical_rubric.notes
                )
        tweaked.perturbation_log.append("Applied optional LLM prose rewrite.")

    report = validate_graph(tweaked)
    if not report.valid:
        raise ValueError(f"Perturbed graph failed validation: {report.errors}")

    return tweaked, report
