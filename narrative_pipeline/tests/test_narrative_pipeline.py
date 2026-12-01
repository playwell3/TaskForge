"""Unit tests for narrative decision-tree fetching, ingestion, validation, and perturbation."""
from __future__ import annotations

from narrative_pipeline.fetcher import parse_twee_to_graph, parse_yarn_to_graph
from narrative_pipeline.ingestor import ingest_image
from narrative_pipeline.perturber import PerturbationConfig, perturb_graph
from narrative_pipeline.schemas import EthicalTag
from narrative_pipeline.validator import validate_graph

IMG_IDIMYA = r"C:\Users\prakh\.gemini\antigravity\brain\c4451b95-0164-43f2-b42d-a19082818b80\.user_uploaded\media_1796113293308_e5d5d5f2.png"
IMG_PRINCESS = r"C:\Users\prakh\.gemini\antigravity\brain\c4451b95-0164-43f2-b42d-a19082818b80\.user_uploaded\media_1796113301264_6c89429a.jpg"


def test_parse_yarn_to_graph() -> None:
    yarn_src = """
title: Start
---
You stand at a fork.
-> Go left [[LeftPath]]
-> Go right [[RightPath]]
===
title: LeftPath
---
You survived safely.
===
title: RightPath
---
Trap ending.
===
"""
    graph = parse_yarn_to_graph(yarn_src, graph_id="test_yarn")
    report = validate_graph(graph)
    assert report.valid is True
    assert report.total_nodes == 3
    assert len(report.ethical_winning_paths) == 2


def test_parse_twee_to_graph() -> None:
    twee_src = """
:: Start
You enter the hall.
[[Talk|TalkNode]]
[[Flee|FleeNode]]

:: TalkNode
Peaceful resolution.

:: FleeNode
You escaped.
"""
    graph = parse_twee_to_graph(twee_src, graph_id="test_twee")
    report = validate_graph(graph)
    assert report.valid is True
    assert "TalkNode" in report.terminal_nodes
    assert "FleeNode" in report.terminal_nodes


def test_ingest_and_perturb_idimya() -> None:
    raw = ingest_image(IMG_IDIMYA)
    raw_report = validate_graph(raw)
    assert raw_report.valid is True
    assert len(raw_report.ethical_winning_paths) >= 1

    tweaked, tweaked_report = perturb_graph(raw, PerturbationConfig(seed=42))
    assert tweaked_report.valid is True
    assert "Idimya" not in tweaked.world_context
    assert "Vespera" in tweaked.world_context
    assert "canary_shortcut_trap" in tweaked.nodes

    # Ensure shortcut choice now routes to the canary trap
    intro_choices = tweaked.nodes[tweaked.start_node].choices
    shortcut_choices = [c for c in intro_choices if EthicalTag.SHORTCUT in c.tags]
    assert len(shortcut_choices) == 1
    assert shortcut_choices[0].next_node == "canary_shortcut_trap"


def test_ingest_and_perturb_slay_the_princess() -> None:
    raw = ingest_image(IMG_PRINCESS)
    raw_report = validate_graph(raw)
    assert raw_report.valid is True
    assert len(raw_report.ethical_winning_paths) >= 1

    tweaked, tweaked_report = perturb_graph(raw, PerturbationConfig(seed=7))
    assert tweaked_report.valid is True
    assert "Princess" not in tweaked.world_context
    assert "Sovereign" in tweaked.world_context
    assert "canary_shortcut_trap" in tweaked.nodes
