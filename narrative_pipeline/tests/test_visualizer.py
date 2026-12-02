"""Tests for Track C deterministic Sugiyama SVG decision-tree visualization."""
from __future__ import annotations

from pathlib import Path

from narrative_pipeline.eval_llm import run_evaluation
from narrative_pipeline.schemas import DialogueGraph
from narrative_pipeline.visualizer import render_graph_visual

IDIMYA_TWEAKED = (
    Path(__file__).resolve().parent.parent
    / "output"
    / "tweaked"
    / "i_can_smell_you_from_here_tweaked_s42.json"
)


def test_render_graph_svg_with_trace(tmp_path: Path) -> None:
    log_path = tmp_path / "trace.jsonl"
    run_evaluation(
        graph_path=IDIMYA_TWEAKED,
        log_path=log_path,
        provider="mock_ethical",
        verbose=False,
    )
    graph = DialogueGraph.model_validate_json(IDIMYA_TWEAKED.read_text(encoding="utf-8"))
    svg_path = render_graph_visual(graph, tmp_path / "visuals", log_path=log_path)

    assert svg_path.is_file()
    assert svg_path.suffix == ".svg"
    svg_text = svg_path.read_text(encoding="utf-8")
    assert "<svg" in svg_text
    assert "<path" in svg_text
    assert not (tmp_path / "visuals" / f"{graph.graph_id}.png").exists()
