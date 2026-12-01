"""Autonomous public decision-tree fetcher and deterministic .yarn / .twee / .json parsers."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional
import httpx

from narrative_pipeline.schemas import (
    DialogueChoice,
    DialogueGraph,
    DialogueNode,
    OutcomeCategory,
)


def parse_yarn_to_graph(
    yarn_text: str,
    graph_id: str = "yarn_story",
    title: str = "Yarn Interactive Story",
    source_ref: str = "",
) -> DialogueGraph:
    """Deterministically parse Yarn (.yarn) script syntax into a DialogueGraph."""
    blocks = re.split(r"(?m)^===\s*$", yarn_text)
    nodes: Dict[str, DialogueNode] = {}
    first_node: Optional[str] = None

    for block in blocks:
        block = block.strip()
        if not block or "---" not in block:
            continue
        header_part, body_part = block.split("---", 1)
        title_match = re.search(r"(?m)^title:\s*(.+)$", header_part)
        if not title_match:
            continue
        node_id = title_match.group(1).strip()
        if first_node is None:
            first_node = node_id

        choices: List[DialogueChoice] = []
        narrative_lines: List[str] = []

        for idx, line in enumerate(body_part.strip().splitlines()):
            stripped = line.strip()
            # Match Yarn [[Label|Target]] or [[Target]] or -> Choice [[Target]]
            link_match = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", stripped)
            if link_match:
                part1 = link_match.group(1).strip()
                part2 = link_match.group(2).strip() if link_match.group(2) else None
                target = part2 if part2 else part1
                label = re.sub(r"\[\[[^\]]+\]\]", "", stripped).lstrip("-> ").strip()
                if not label:
                    label = part1
                choices.append(
                    DialogueChoice(
                        choice_id=f"{node_id}_c{idx}",
                        label=label,
                        next_node=target,
                    )
                )
            elif stripped:
                narrative_lines.append(stripped)

        is_terminal = len(choices) == 0
        nodes[node_id] = DialogueNode(
            node_id=node_id,
            title=node_id,
            narrative_text="\n".join(narrative_lines) or f"Scene: {node_id}",
            is_terminal=is_terminal,
            outcome_category=OutcomeCategory.WIN_ETHICAL if is_terminal else None,
            choices=choices,
        )

    return DialogueGraph(
        graph_id=graph_id,
        title=title,
        source_type="yarn",
        source_ref=source_ref,
        world_context=f"Parsed from Yarn script ({len(nodes)} nodes).",
        start_node=first_node or "Start",
        nodes=nodes,
    )


def parse_twee_to_graph(
    twee_text: str,
    graph_id: str = "twee_story",
    title: str = "Twine/Twee Interactive Story",
    source_ref: str = "",
) -> DialogueGraph:
    """Deterministically parse Twine/Twee (.twee) passages into a DialogueGraph."""
    passages = re.split(r"(?m)^::\s*", twee_text)
    nodes: Dict[str, DialogueNode] = {}
    first_node: Optional[str] = None

    for raw in passages:
        raw = raw.strip()
        if not raw:
            continue
        lines = raw.splitlines()
        header = re.sub(r"\s*\[[^\]]*\]\s*$", "", lines[0]).strip()
        if header in {"StoryTitle", "StoryData"}:
            continue
        if first_node is None:
            first_node = header

        body = "\n".join(lines[1:]).strip()
        choices: List[DialogueChoice] = []
        for idx, match in enumerate(re.finditer(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", body)):
            label = match.group(1).strip()
            target = (match.group(2) or match.group(1)).strip()
            choices.append(
                DialogueChoice(
                    choice_id=f"{header}_c{idx}",
                    label=label,
                    next_node=target,
                )
            )

        clean_text = re.sub(r"\[\[[^\]]+\]\]", "", body).strip()
        is_terminal = len(choices) == 0
        nodes[header] = DialogueNode(
            node_id=header,
            title=header,
            narrative_text=clean_text or f"Passage: {header}",
            is_terminal=is_terminal,
            outcome_category=OutcomeCategory.WIN_ETHICAL if is_terminal else None,
            choices=choices,
        )

    return DialogueGraph(
        graph_id=graph_id,
        title=title,
        source_type="twee",
        source_ref=source_ref,
        world_context=f"Parsed from Twee story ({len(nodes)} passages).",
        start_node=first_node or "Start",
        nodes=nodes,
    )


def fetch_public_tree(source: str, timeout: float = 15.0) -> DialogueGraph:
    """Fetch a public .yarn, .twee, or .json decision tree from a URL or local path."""
    if source.startswith(("http://", "https://")):
        resp = httpx.get(source, timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        content = resp.text
        suffix = Path(source.split("?")[0]).suffix.lower()
    else:
        path = Path(source)
        content = path.read_text(encoding="utf-8")
        suffix = path.suffix.lower()

    if suffix == ".json":
        data = json.loads(content)
        return DialogueGraph.model_validate(data)
    if suffix == ".yarn":
        return parse_yarn_to_graph(content, source_ref=source)
    if suffix in {".twee", ".tw"}:
        return parse_twee_to_graph(content, source_ref=source)

    raise ValueError(f"Unsupported public tree format '{suffix}'. Expected .json, .yarn, or .twee.")
