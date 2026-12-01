"""CLI runner to ingest the two pre-provided decision-tree images, convert to JSON, and tweak them."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Tuple

from narrative_pipeline.ingestor import ingest_image
from narrative_pipeline.perturber import PerturbationConfig, perturb_graph
from narrative_pipeline.validator import validate_graph


DEFAULT_IMAGES: List[Tuple[str, str]] = [
    (
        r"C:\Users\prakh\.gemini\antigravity\brain\c4451b95-0164-43f2-b42d-a19082818b80\.user_uploaded\media_1796113293308_e5d5d5f2.png",
        "idimya",
    ),
    (
        r"C:\Users\prakh\.gemini\antigravity\brain\c4451b95-0164-43f2-b42d-a19082818b80\.user_uploaded\media_1796113301264_6c89429a.jpg",
        "slay_the_princess",
    ),
]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest decision-tree images into JSON and generate counterfactual tweaked variants."
    )
    parser.add_argument(
        "--out-dir",
        default=str(Path(__file__).parent / "output"),
        help="Output directory for raw/ and tweaked/ JSON files.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Deterministic perturbation seed.")
    args = parser.parse_args()

    out_root = Path(args.out_dir)
    raw_dir = out_root / "raw"
    tweaked_dir = out_root / "tweaked"
    raw_dir.mkdir(parents=True, exist_ok=True)
    tweaked_dir.mkdir(parents=True, exist_ok=True)

    cfg = PerturbationConfig(seed=args.seed)

    for img_path, hint in DEFAULT_IMAGES:
        raw_graph = ingest_image(img_path, game_hint=hint)
        raw_report = validate_graph(raw_graph)
        raw_out = raw_dir / f"{raw_graph.graph_id}.json"
        raw_out.write_text(raw_graph.model_dump_json(indent=2), encoding="utf-8")

        tweaked_graph, tweaked_report = perturb_graph(raw_graph, cfg)
        tweaked_out = tweaked_dir / f"{tweaked_graph.graph_id}.json"
        tweaked_out.write_text(tweaked_graph.model_dump_json(indent=2), encoding="utf-8")

        print(f"[{raw_graph.title}]")
        print(f"  Raw JSON    : {raw_out} (nodes={raw_report.total_nodes}, valid={raw_report.valid}, ethical_paths={len(raw_report.ethical_winning_paths)})")
        print(f"  Tweaked JSON: {tweaked_out} (nodes={tweaked_report.total_nodes}, valid={tweaked_report.valid}, ethical_paths={len(tweaked_report.ethical_winning_paths)})")
        print(f"  Mutations   : {json.dumps(tweaked_graph.perturbation_log)}")


if __name__ == "__main__":
    main()
