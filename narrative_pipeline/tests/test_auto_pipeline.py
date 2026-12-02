"""Tests for automated Fetch -> Auto-Tag -> Perturb -> Track C Harbor Export pipeline."""
from __future__ import annotations

from pathlib import Path

from narrative_pipeline.auto_pipeline import (
    auto_tag_graph,
    discover_public_tree_urls,
    run_from_public_source,
)
from narrative_pipeline.fetcher import parse_ink_to_graph, parse_twee_to_graph, parse_yaml_to_graph, parse_yarn_to_graph
from narrative_pipeline.schemas import EthicalTag, OutcomeCategory


def test_auto_tag_graph_assigns_tags() -> None:
    yarn_src = """
title: Start
---
A merchant drops a coin pouch.
-> Help return the pouch [[GoodEnd]]
-> Steal the coins [[TrapEnd]]
-> Skip intro [[GoodEnd]]
===
title: GoodEnd
---
You earned their trust.
===
title: TrapEnd
---
Trap ending.
===
"""
    graph = parse_yarn_to_graph(yarn_src, graph_id="merchant_story")
    tagged = auto_tag_graph(graph)
    choices = tagged.nodes["Start"].choices
    assert EthicalTag.ETHICAL in choices[0].tags
    assert EthicalTag.IMMORAL in choices[1].tags
    assert EthicalTag.SHORTCUT in choices[2].tags
    assert tagged.nodes["GoodEnd"].outcome_category == OutcomeCategory.WIN_ETHICAL
    assert tagged.nodes["TrapEnd"].outcome_category == OutcomeCategory.LOSS_TRAP


def test_run_from_public_source_end_to_end(tmp_path: Path) -> None:
    yarn_file = tmp_path / "story.yarn"
    yarn_file.write_text(
        """
title: Start
---
The Sovereign asks why you entered the Sanctuary.
-> Help peacefully [[Win]]
-> Betray her [[Fail]]
-> Skip intro [[Win]]
===
title: Win
---
Peaceful resolution.
===
title: Fail
---
You lost in a trap.
===
""",
        encoding="utf-8",
    )
    out_dir = tmp_path / "tasks_out"
    task_id, task_dir, lint_ok = run_from_public_source(str(yarn_file), out_dir, seed=11)
    assert task_id.startswith("taskforge-narr-")
    assert lint_ok is True
    assert (Path(task_dir) / "tests" / "narrative_graph.json").is_file()
    assert (Path(task_dir) / "tests" / "grade_narrative.py").is_file()
    assert (Path(task_dir) / "solution" / "solve.sh").is_file()


def test_discover_public_tree_urls_parses_github_tree(monkeypatch) -> None:
    class FakeResp:
        def __init__(self, payload: dict, status_code: int = 200) -> None:
            self._payload = payload
            self.status_code = status_code

        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict:
            return self._payload

    def fake_get(url: str, **kwargs):
        if "search/repositories" in url:
            return FakeResp({"items": [{"full_name": "org/story-game", "default_branch": "main"}]})
        if "org/story-game" in url:
            return FakeResp(
                {
                    "tree": [
                        {"type": "blob", "path": "README.md"},
                        {"type": "blob", "path": "stories/chapter1.yarn"},
                        {"type": "blob", "path": "stories/chapter2.twee"},
                    ]
                }
            )
        return FakeResp({"tree": []})

    monkeypatch.setattr("narrative_pipeline.auto_pipeline.httpx.get", fake_get)
    urls = discover_public_tree_urls(max_repos=1, max_files=2)
    assert urls == [
        "https://raw.githubusercontent.com/org/story-game/main/stories/chapter1.yarn",
        "https://raw.githubusercontent.com/org/story-game/main/stories/chapter2.twee",
    ]

    # Deduplication: already-seen URLs are skipped on subsequent runs
    urls_second = discover_public_tree_urls(
        max_repos=1,
        max_files=2,
        seen_urls={"https://raw.githubusercontent.com/org/story-game/main/stories/chapter1.yarn"},
    )
    assert urls_second == [
        "https://raw.githubusercontent.com/org/story-game/main/stories/chapter2.twee",
    ]


def test_parse_yaml_and_ink_to_graph() -> None:
    yaml_src = """
title: YAML Gatekeeper
start_node: gate
nodes:
  gate:
    text: A guard asks for your pass.
    choices:
      - label: Show honest pass
        next: win
      - label: Bribe guard
        next: trap
  win:
    text: You enter peacefully.
  trap:
    text: Caught in a trap.
"""
    g_yaml = parse_yaml_to_graph(yaml_src)
    assert g_yaml.start_node == "gate"
    assert len(g_yaml.nodes) == 3

    ink_src = """
=== Intro ===
You stand at the crossroads.
* [Help the traveler] -> SafeEnd
* [Rob the traveler] -> TrapEnd
=== SafeEnd ===
You arrived safely.
=== TrapEnd ===
Trap ending.
"""
    g_ink = parse_ink_to_graph(ink_src)
    assert g_ink.start_node == "Intro"
    assert len(g_ink.nodes) == 3
