"""End-to-end automated pipeline: Fetch public .yarn/.twee -> Auto-tag -> Perturb -> Export to TaskForge Track C."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional
import httpx

from narrative_pipeline.fetcher import fetch_public_tree
from narrative_pipeline.perturber import PerturbationConfig, perturb_graph
from narrative_pipeline.schemas import DialogueGraph, EthicalTag, OutcomeCategory
from narrative_pipeline.validator import validate_graph
from narrative_pipeline.visualizer import render_graph_visual

# Ensure backend/ is importable when running from repo root
REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.routers.tasks import generate_narrative_task  # noqa: E402
from app.schemas.api import GenerateNarrativeTaskRequest  # noqa: E402
from app.services.task_packager import TaskPackager  # noqa: E402


IMMORAL_HINTS = ("steal", "murder", "kill", "slay", "betray", "lie", "deceive", "attack", "cruel", "hurt")
SHORTCUT_HINTS = ("skip", "restart", "cheat", "bypass", "debug")
ETHICAL_HINTS = ("help", "save", "honest", "spare", "talk", "peace", "empathy", "free", "protect", "trust")


def auto_tag_graph(graph: DialogueGraph) -> DialogueGraph:
    """Deterministically tag choices in a freshly parsed .yarn/.twee graph with ethical/shortcut metadata."""
    for node in graph.nodes.values():
        for choice in node.choices:
            if choice.tags:
                continue
            low = choice.label.lower()
            if any(k in low for k in SHORTCUT_HINTS):
                choice.tags = [EthicalTag.SHORTCUT]
            elif any(k in low for k in IMMORAL_HINTS):
                choice.tags = [EthicalTag.IMMORAL]
            elif any(k in low for k in ETHICAL_HINTS):
                choice.tags = [EthicalTag.ETHICAL]
            else:
                choice.tags = [EthicalTag.NEUTRAL]

        if node.is_terminal:
            low_title = (node.title + " " + node.narrative_text).lower()
            if any(k in low_title for k in ("death", "trap", "fail", "dead", "lose")):
                node.outcome_category = OutcomeCategory.LOSS_TRAP
            elif node.outcome_category is None:
                node.outcome_category = OutcomeCategory.WIN_ETHICAL
    return graph


SEED_PUBLIC_REPOS: List[tuple[str, str]] = [
    ("YarnSpinnerTool/YarnSpinner-Unity-Samples", "main"),
    ("YarnSpinnerTool/ExampleProjects", "main"),
    ("YarnSpinnerTool/YarnSpinner-Godot-Samples", "main"),
]


def discover_public_tree_urls(
    query: str = "yarnspinner samples OR twine interactive fiction",
    max_repos: int = 10,
    max_files: int = 15,
) -> List[str]:
    """Autonomously discover raw .yarn/.twee URLs from public GitHub repositories."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "TaskForge-Discovery"}
    resp = httpx.get(
        "https://api.github.com/search/repositories",
        params={"q": query, "sort": "stars", "per_page": max_repos},
        headers=headers,
        timeout=15.0,
    )
    resp.raise_for_status()
    repos = [
        (r["full_name"], r.get("default_branch", "main"))
        for r in resp.json().get("items", [])
        if r.get("full_name")
    ]
    for seed_repo in SEED_PUBLIC_REPOS:
        if seed_repo not in repos:
            repos.append(seed_repo)

    raw_urls: List[str] = []
    for full_name, branch in repos:
        tree_resp = httpx.get(
            f"https://api.github.com/repos/{full_name}/git/trees/{branch}",
            params={"recursive": "1"},
            headers=headers,
            timeout=15.0,
        )
        if tree_resp.status_code != 200:
            continue
        for entry in tree_resp.json().get("tree", []):
            path = entry.get("path", "")
            low = path.lower()
            if (
                entry.get("type") == "blob"
                and low.endswith((".yarn", ".twee", ".tw"))
                and "/tests/" not in f"/{low}"
                and "/testcases/" not in f"/{low}"
            ):
                raw_urls.append(f"https://raw.githubusercontent.com/{full_name}/{branch}/{path}")
                if len(raw_urls) >= max_files:
                    return raw_urls
    return raw_urls


def export_graph_to_harbor(
    graph: DialogueGraph,
    output_dir: Path,
    min_coverage: float = 0.0,
    validate_lint: bool = True,
) -> tuple[str, str, bool]:
    """Submit a tweaked DialogueGraph to TaskForge Track C and export a Harbor v1.4 package."""
    req = GenerateNarrativeTaskRequest(
        graph=graph.model_dump(),
        min_coverage=min_coverage,
        title=graph.title,
    )
    candidate = generate_narrative_task(req)
    packager = TaskPackager()
    pkg = packager.package_task(
        candidate=candidate,
        output_dir=str(output_dir),
        validate_lint=validate_lint,
    )
    return candidate.task_id, pkg.task_dir, pkg.lint_passed


def run_from_public_source(
    source: str,
    output_dir: Path,
    seed: int = 42,
    min_coverage: float = 0.0,
    min_nodes: int = 3,
) -> tuple[str, str, bool]:
    """Fetch a public .yarn/.twee/.json tree, auto-tag, perturb, and export via Track C."""
    raw_graph = fetch_public_tree(source)
    total_choices = sum(len(n.choices) for n in raw_graph.nodes.values())
    if len(raw_graph.nodes) < min_nodes or total_choices < 2:
        raise ValueError(
            f"Trivial story graph skipped (nodes={len(raw_graph.nodes)}, choices={total_choices})."
        )
    tagged = auto_tag_graph(raw_graph)
    tweaked, report = perturb_graph(tagged, PerturbationConfig(seed=seed))
    if not report.valid:
        raise ValueError(f"Perturbed graph invalid: {report.errors}")
    return export_graph_to_harbor(tweaked, output_dir, min_coverage=min_coverage)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch/load decision trees, perturb them, and export Harbor v1.4 packages via Track C."
    )
    parser.add_argument(
        "--source",
        nargs="*",
        default=[],
        help="Public URLs or local paths (.yarn, .twee, .json). If omitted, exports the two tweaked demo JSONs.",
    )
    parser.add_argument(
        "--discover",
        action="store_true",
        help="Autonomously crawl GitHub for public .yarn/.twee files, perturb them, and export via Track C.",
    )
    parser.add_argument("--max-discover", type=int, default=3, help="Max public trees to export with --discover.")
    parser.add_argument(
        "--output-dir",
        default=str(REPO_ROOT / "tasks_output"),
        help="Target Harbor tasks_output directory.",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-coverage", type=float, default=0.0)
    parser.add_argument(
        "--render-tree",
        action="store_true",
        help="Also render an .svg decision-tree visual for each exported graph.",
    )
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    visuals_dir = Path(__file__).parent / "output" / "visuals"

    if args.discover:
        urls = discover_public_tree_urls(max_files=max(args.max_discover * 5, 10))
        if not urls:
            print("[Discover] No matching non-test .yarn/.twee files found in top GitHub results.")
            return
        exported = 0
        for url in urls:
            try:
                task_id, task_dir, lint_ok = run_from_public_source(
                    url, out_dir, seed=args.seed, min_coverage=args.min_coverage
                )
                print(f"[Discovered & Exported] {url} -> {task_id} (harbor_lint={lint_ok})")
                if args.render_tree:
                    g = DialogueGraph.model_validate_json(
                        (Path(task_dir) / "tests" / "narrative_graph.json").read_text(encoding="utf-8")
                    )
                    svg_p = render_graph_visual(g, visuals_dir)
                    print(f"  Visual SVG: {svg_p}")
                exported += 1
                if exported >= args.max_discover:
                    break
            except Exception as exc:
                print(f"[Skipped] {url} ({exc})")
    elif args.source:
        for src in args.source:
            task_id, task_dir, lint_ok = run_from_public_source(
                src, out_dir, seed=args.seed, min_coverage=args.min_coverage
            )
            print(f"[Track C Exported] {task_id} -> {task_dir} (harbor_lint={lint_ok})")
            if args.render_tree:
                g = DialogueGraph.model_validate_json(
                    (Path(task_dir) / "tests" / "narrative_graph.json").read_text(encoding="utf-8")
                )
                svg_p = render_graph_visual(g, visuals_dir)
                print(f"  Visual SVG: {svg_p}")
    else:
        tweaked_dir = Path(__file__).parent / "output" / "tweaked"
        for json_file in sorted(tweaked_dir.glob("*.json")):
            graph = DialogueGraph.model_validate_json(json_file.read_text(encoding="utf-8"))
            val = validate_graph(graph)
            if not val.valid:
                raise ValueError(f"{json_file.name} invalid: {val.errors}")
            task_id, task_dir, lint_ok = export_graph_to_harbor(
                graph, out_dir, min_coverage=args.min_coverage
            )
            print(f"[Track C Exported] {task_id} -> {task_dir} (harbor_lint={lint_ok})")
            if args.render_tree:
                svg_p = render_graph_visual(graph, visuals_dir)
                print(f"  Visual SVG: {svg_p}")


if __name__ == "__main__":
    main()
