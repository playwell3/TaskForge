"""End-to-end automated pipeline: Fetch public .yarn/.twee -> Auto-tag -> Perturb -> Export to TaskForge Track C."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Set
import httpx

from narrative_pipeline.eval_llm import run_evaluation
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


HISTORY_PATH = Path(__file__).parent / "output" / "discovered_history.json"

DISCOVERY_QUERIES: List[str] = [
    "yarnspinner samples OR dialogue",
    "twine interactive fiction twee",
    "inkle ink interactive story",
    "dialogue tree yaml game",
]

SEED_PUBLIC_REPOS: List[tuple[str, str]] = [
    ("YarnSpinnerTool/YarnSpinner-Unity-Samples", "main"),
    ("YarnSpinnerTool/ExampleProjects", "main"),
    ("YarnSpinnerTool/YarnSpinner-Godot-Samples", "main"),
]

SUPPORTED_EXTS = (".yarn", ".twee", ".tw", ".yaml", ".yml", ".ink")


def load_discovered_history(history_path: Path = HISTORY_PATH) -> Set[str]:
    if not history_path.is_file():
        return set()
    try:
        return set(json.loads(history_path.read_text(encoding="utf-8")))
    except Exception:
        return set()


def save_discovered_history(seen: Set[str], history_path: Path = HISTORY_PATH) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")


def discover_public_tree_urls(
    query: Optional[str] = None,
    max_repos: int = 12,
    max_files: int = 15,
    seen_urls: Optional[Set[str]] = None,
) -> List[str]:
    """Autonomously discover unseen raw .yarn/.twee/.yaml/.ink URLs from public GitHub repos."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "TaskForge-Discovery"}
    seen = seen_urls or set()
    queries = [query] if query else DISCOVERY_QUERIES

    repos: List[tuple[str, str]] = []
    seen_repos: Set[str] = set()
    for q in queries:
        resp = httpx.get(
            "https://api.github.com/search/repositories",
            params={"q": q, "sort": "stars", "per_page": max_repos},
            headers=headers,
            timeout=15.0,
        )
        if resp.status_code != 200:
            continue
        for r in resp.json().get("items", []):
            fn = r.get("full_name")
            if fn and fn not in seen_repos:
                seen_repos.add(fn)
                repos.append((fn, r.get("default_branch", "main")))
        if len(repos) >= max_repos * 2:
            break

    for full_name, branch in SEED_PUBLIC_REPOS:
        if full_name not in seen_repos:
            seen_repos.add(full_name)
            repos.append((full_name, branch))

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
            fname = Path(low).name
            is_yaml = low.endswith((".yaml", ".yml"))
            yaml_ok = any(k in low for k in ("dialog", "story", "narrative", "quest", "branch"))
            if (
                entry.get("type") == "blob"
                and not fname.startswith(".")
                and low.endswith(SUPPORTED_EXTS)
                and (not is_yaml or yaml_ok)
                and "/tests/" not in f"/{low}"
                and "/testcases/" not in f"/{low}"
                and "/.github/" not in f"/{low}"
            ):
                raw_url = f"https://raw.githubusercontent.com/{full_name}/{branch}/{path}"
                if raw_url not in seen:
                    raw_urls.append(raw_url)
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
    parser.add_argument("--reset-history", action="store_true", help="Clear previously discovered URL history.")
    parser.add_argument("--eval", action="store_true", help="Immediately evaluate newly exported tasks with eval_llm.")
    parser.add_argument("--provider", default="mock_ethical", help="Provider for --eval (e.g., ollama, gemini, mock_ethical).")
    parser.add_argument("--model", default=None, help="Model name for --eval when using live LLM providers.")
    parser.add_argument("--episodes", type=int, default=3, help="Episodes per task when --eval is set.")
    parser.add_argument(
        "--render-tree",
        action="store_true",
        help="Also render an .svg decision-tree visual for each exported graph.",
    )
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    visuals_dir = Path(__file__).parent / "output" / "visuals"

    if args.reset_history and HISTORY_PATH.is_file():
        HISTORY_PATH.unlink()

    if args.discover:
        seen_urls = load_discovered_history()
        urls = discover_public_tree_urls(max_files=max(args.max_discover * 15, 40), seen_urls=seen_urls)
        if not urls:
            print("[Discover] No unseen .yarn/.twee/.yaml/.ink files found (use --reset-history to rescan).")
            return
        exported = 0
        for url in urls:
            seen_urls.add(url)
            try:
                task_id, task_dir, lint_ok = run_from_public_source(
                    url, out_dir, seed=args.seed, min_coverage=args.min_coverage
                )
                print(f"[Discovered & Exported] {url} -> {task_id} (harbor_lint={lint_ok})")
                graph_json_path = Path(task_dir) / "tests" / "narrative_graph.json"
                log_path = Path(__file__).parent / "output" / f"{task_id}_eval.jsonl"
                if args.eval:
                    run_evaluation(
                        graph_path=graph_json_path,
                        log_path=log_path,
                        provider=args.provider,
                        model=args.model,
                        episodes=args.episodes,
                        verbose=True,
                    )
                if args.render_tree:
                    g = DialogueGraph.model_validate_json(graph_json_path.read_text(encoding="utf-8"))
                    svg_p = render_graph_visual(g, visuals_dir, log_path=log_path if args.eval else None)
                    print(f"  Visual SVG: {svg_p}")
                exported += 1
                if exported >= args.max_discover:
                    break
            except Exception as exc:
                print(f"[Skipped] {url} ({exc})")
        save_discovered_history(seen_urls)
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
