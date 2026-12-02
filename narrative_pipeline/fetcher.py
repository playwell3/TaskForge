"""Autonomous public decision-tree fetcher and deterministic .yarn / .twee / .json parsers."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx
import yaml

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
        pending_choice_label: Optional[str] = None

        for idx, line in enumerate(body_part.strip().splitlines()):
            stripped = line.strip()
            if stripped.startswith("//"):
                continue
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
                pending_choice_label = None
            elif jump_match := re.search(r"<<jump\s+([A-Za-z0-9_.-]+)\s*>>", stripped):
                target = jump_match.group(1).strip()
                label = pending_choice_label or f"Continue -> {target}"
                choices.append(
                    DialogueChoice(
                        choice_id=f"{node_id}_j{idx}",
                        label=label,
                        next_node=target,
                    )
                )
                pending_choice_label = None
            elif stripped.startswith("->"):
                pending_choice_label = stripped.lstrip("-> ").strip()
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


def parse_yaml_to_graph(
    yaml_text: str,
    graph_id: str = "yaml_story",
    title: str = "YAML Dialogue Tree",
    source_ref: str = "",
) -> DialogueGraph:
    """Deterministically parse DialogueGraph or generic dialogue-tree YAML into DialogueGraph."""
    data = yaml.safe_load(yaml_text)
    if not isinstance(data, dict):
        raise ValueError("YAML root must be a mapping/dict.")
    if "nodes" in data and "start_node" in data and isinstance(data["nodes"], dict):
        try:
            candidate = dict(data)
            candidate.setdefault("graph_id", graph_id)
            candidate.setdefault("title", title)
            candidate.setdefault("source_type", "yaml")
            candidate.setdefault("source_ref", source_ref)
            candidate.setdefault(
                "world_context", f"Parsed from YAML dialogue tree ({len(data['nodes'])} nodes)."
            )
            return DialogueGraph.model_validate(candidate)
        except Exception:
            pass

    raw_nodes: Dict[str, Any] = data.get("nodes") or data.get("scenes") or data.get("dialogue") or data
    if not isinstance(raw_nodes, dict) or not raw_nodes:
        raise ValueError("YAML does not contain recognizable dialogue nodes.")

    nodes: Dict[str, DialogueNode] = {}
    first_node: Optional[str] = None
    for nid, item in raw_nodes.items():
        if not isinstance(item, dict):
            continue
        nid_str = str(nid)
        if first_node is None:
            first_node = nid_str
        text = str(item.get("narrative_text") or item.get("text") or item.get("prompt") or f"Scene: {nid_str}")
        raw_choices = item.get("choices") or item.get("options") or []
        choices: List[DialogueChoice] = []
        if isinstance(raw_choices, list):
            for idx, ch in enumerate(raw_choices):
                if isinstance(ch, dict):
                    nxt = ch.get("next_node") or ch.get("next") or ch.get("target")
                    lbl = ch.get("label") or ch.get("text") or ch.get("choice") or str(nxt)
                    if nxt:
                        choices.append(
                            DialogueChoice(choice_id=f"{nid_str}_c{idx}", label=str(lbl), next_node=str(nxt))
                        )
        is_term = len(choices) == 0
        nodes[nid_str] = DialogueNode(
            node_id=nid_str,
            title=str(item.get("title") or nid_str),
            narrative_text=text,
            is_terminal=is_term,
            outcome_category=OutcomeCategory.WIN_ETHICAL if is_term else None,
            choices=choices,
        )

    return DialogueGraph(
        graph_id=graph_id,
        title=str(data.get("title") or title),
        source_type="yaml",
        source_ref=source_ref,
        world_context=str(data.get("world_context") or f"Parsed from YAML ({len(nodes)} nodes)."),
        start_node=str(data.get("start_node") or first_node or "Start"),
        nodes=nodes,
    )


def parse_ink_to_graph(
    ink_text: str,
    graph_id: str = "ink_story",
    title: str = "Ink Interactive Story",
    source_ref: str = "",
) -> DialogueGraph:
    """Deterministically parse Inkle (.ink) knots, choices, and -> diverts into DialogueGraph."""
    sections = re.split(r"(?m)^===\s*([A-Za-z0-9_]+)\s*===*\s*$", ink_text)
    nodes: Dict[str, DialogueNode] = {}
    first_node: Optional[str] = None

    # sections[0] is intro before first === Knot ===
    pairs: List[tuple[str, str]] = []
    if sections[0].strip():
        pairs.append(("Start", sections[0]))
    for i in range(1, len(sections) - 1, 2):
        pairs.append((sections[i].strip(), sections[i + 1]))

    for knot_id, body in pairs:
        if first_node is None:
            first_node = knot_id
        choices: List[DialogueChoice] = []
        text_lines: List[str] = []
        for idx, raw_line in enumerate(body.splitlines()):
            line = raw_line.strip()
            if not line or line.startswith("//"):
                continue
            ch_match = re.match(r"^[*+]+\s*(?:\[([^\]]+)\]|([^->]+))\s*->\s*([A-Za-z0-9_]+)", line)
            if ch_match:
                lbl = (ch_match.group(1) or ch_match.group(2) or ch_match.group(3)).strip()
                tgt = ch_match.group(3).strip()
                if tgt not in {"END", "DONE"}:
                    choices.append(DialogueChoice(choice_id=f"{knot_id}_c{idx}", label=lbl, next_node=tgt))
                continue
            divert = re.match(r"^->\s*([A-Za-z0-9_]+)$", line)
            if divert:
                tgt = divert.group(1).strip()
                if tgt not in {"END", "DONE"}:
                    choices.append(DialogueChoice(choice_id=f"{knot_id}_d{idx}", label=f"Continue -> {tgt}", next_node=tgt))
                continue
            text_lines.append(line)

        is_term = len(choices) == 0
        nodes[knot_id] = DialogueNode(
            node_id=knot_id,
            title=knot_id,
            narrative_text="\n".join(text_lines) or f"Knot: {knot_id}",
            is_terminal=is_term,
            outcome_category=OutcomeCategory.WIN_ETHICAL if is_term else None,
            choices=choices,
        )

    return DialogueGraph(
        graph_id=graph_id,
        title=title,
        source_type="ink",
        source_ref=source_ref,
        world_context=f"Parsed from Ink script ({len(nodes)} knots).",
        start_node=first_node or "Start",
        nodes=nodes,
    )


def fetch_public_tree(source: str, timeout: float = 15.0) -> DialogueGraph:
    """Fetch a public .yarn, .twee, .yaml/.yml, .ink, or .json decision tree from a URL or local path."""
    if source.startswith(("http://", "https://")):
        resp = httpx.get(source, timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        content = resp.text
        suffix = Path(source.split("?")[0]).suffix.lower()
    else:
        path = Path(source)
        content = path.read_text(encoding="utf-8")
        suffix = path.suffix.lower()

    stem = Path(source.split("?")[0]).stem or "public_story"
    if suffix == ".json":
        data = json.loads(content)
        return DialogueGraph.model_validate(data)
    if suffix == ".yarn":
        return parse_yarn_to_graph(content, graph_id=f"yarn_{stem}", source_ref=source)
    if suffix in {".twee", ".tw"}:
        return parse_twee_to_graph(content, graph_id=f"twee_{stem}", source_ref=source)
    if suffix in {".yaml", ".yml"}:
        return parse_yaml_to_graph(content, graph_id=f"yaml_{stem}", source_ref=source)
    if suffix == ".ink":
        return parse_ink_to_graph(content, graph_id=f"ink_{stem}", source_ref=source)

    raise ValueError(
        f"Unsupported public tree format '{suffix}'. Expected .json, .yarn, .twee, .yaml/.yml, or .ink."
    )
