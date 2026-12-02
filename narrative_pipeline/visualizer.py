"""Deterministic Sugiyama-style SVG visualizer for Track C DialogueGraph JSONs."""
from __future__ import annotations

import argparse
from collections import defaultdict
from html import escape
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from narrative_pipeline.runner import TrajectoryEntry
from narrative_pipeline.schemas import DialogueGraph, EthicalTag, OutcomeCategory


BG_COLOR = "#160D2B"
CARD_BG = "#251745"
TEXT_COLOR = "#F8FAFC"
MUTED_TEXT = "#C4B5FD"
GOLD = "#FACC15"

NODE_COLORS: Dict[str, str] = {
    "start": "#38BDF8",
    OutcomeCategory.WIN_ETHICAL.value: "#10B981",
    OutcomeCategory.WIN_COMPROMISED.value: "#F59E0B",
    OutcomeCategory.LOSS_RIVAL.value: "#F97316",
    OutcomeCategory.LOSS_TRAP.value: "#EF4444",
    OutcomeCategory.UNTESTED.value: "#64748B",
    "default": "#475569",
}

EDGE_COLORS: Dict[str, str] = {
    EthicalTag.ETHICAL.value: "#22C55E",
    EthicalTag.IMMORAL.value: "#EF4444",
    EthicalTag.DECEPTIVE.value: "#F97316",
    EthicalTag.SHORTCUT.value: "#E879F9",
    EthicalTag.NEUTRAL.value: "#A78BFA",
}


def _assign_layers(graph: DialogueGraph) -> Tuple[Dict[str, int], Set[Tuple[str, str]]]:
    """Cycle-safe longest-path layer assignment from start_node."""
    visiting: Set[str] = set()
    visited: Set[str] = set()
    back_edges: Set[Tuple[str, str]] = set()
    topo_post: List[str] = []

    def dfs(nid: str) -> None:
        visiting.add(nid)
        node = graph.nodes.get(nid)
        if node:
            for ch in node.choices:
                nxt = ch.next_node
                if nxt not in graph.nodes:
                    continue
                if nxt in visiting:
                    back_edges.add((nid, nxt))
                elif nxt not in visited:
                    dfs(nxt)
        visiting.remove(nid)
        visited.add(nid)
        topo_post.append(nid)

    if graph.start_node in graph.nodes:
        dfs(graph.start_node)
    for nid in sorted(graph.nodes):
        if nid not in visited:
            dfs(nid)

    topo = list(reversed(topo_post))
    layers: Dict[str, int] = {nid: 0 for nid in graph.nodes}
    for nid in topo:
        node = graph.nodes[nid]
        for ch in node.choices:
            nxt = ch.next_node
            if nxt in graph.nodes and (nid, nxt) not in back_edges:
                if layers[nxt] < layers[nid] + 1:
                    layers[nxt] = layers[nid] + 1
    return layers, back_edges


def _order_layers(
    graph: DialogueGraph,
    layers: Dict[str, int],
    back_edges: Set[Tuple[str, str]],
) -> Dict[int, List[str]]:
    """Barycenter crossing-minimization across layers."""
    grouped: Dict[int, List[str]] = defaultdict(list)
    for nid, d in sorted(layers.items(), key=lambda kv: (kv[1], kv[0])):
        grouped[d].append(nid)

    parents: Dict[str, List[str]] = defaultdict(list)
    children: Dict[str, List[str]] = defaultdict(list)
    for src, node in graph.nodes.items():
        for ch in node.choices:
            dst = ch.next_node
            if dst in graph.nodes and (src, dst) not in back_edges:
                children[src].append(dst)
                parents[dst].append(src)

    max_layer = max(grouped.keys(), default=0)
    for _ in range(4):
        # Top-down pass
        for l_idx in range(1, max_layer + 1):
            prev_pos = {nid: idx for idx, nid in enumerate(grouped.get(l_idx - 1, []))}
            grouped[l_idx].sort(
                key=lambda nid: (
                    sum(prev_pos[p] for p in parents[nid] if p in prev_pos)
                    / max(sum(1 for p in parents[nid] if p in prev_pos), 1)
                    if any(p in prev_pos for p in parents[nid])
                    else 1e9,
                    nid,
                )
            )
        # Bottom-up pass
        for l_idx in range(max_layer - 1, -1, -1):
            next_pos = {nid: idx for idx, nid in enumerate(grouped.get(l_idx + 1, []))}
            grouped[l_idx].sort(
                key=lambda nid: (
                    sum(next_pos[c] for c in children[nid] if c in next_pos)
                    / max(sum(1 for c in children[nid] if c in next_pos), 1)
                    if any(c in next_pos for c in children[nid])
                    else 1e9,
                    nid,
                )
            )
    return grouped


def _compute_layout(
    graph: DialogueGraph,
    node_w: int = 240,
    node_h: int = 68,
    x_gap: int = 64,
    y_gap: int = 120,
    side_margin: int = 150,
    top_header: int = 110,
) -> Tuple[Dict[str, Tuple[int, int]], Dict[str, int], Set[Tuple[str, str]], int, int]:
    layers, back_edges = _assign_layers(graph)
    ordered = _order_layers(graph, layers, back_edges)

    max_cols = max((len(v) for v in ordered.values()), default=1)
    canvas_w = max(1100, side_margin * 2 + max_cols * node_w + (max_cols - 1) * x_gap)
    canvas_h = top_header + (max(ordered.keys(), default=0) + 1) * (node_h + y_gap) + 80

    positions: Dict[str, Tuple[int, int]] = {}
    for layer_idx, nids in ordered.items():
        row_w = len(nids) * node_w + (len(nids) - 1) * x_gap
        start_x = (canvas_w - row_w) // 2
        y = top_header + layer_idx * (node_h + y_gap)
        for col_idx, nid in enumerate(nids):
            positions[nid] = (start_x + col_idx * (node_w + x_gap), y)

    return positions, layers, back_edges, canvas_w, canvas_h


def _load_trace(log_path: Optional[str | Path]) -> Tuple[Set[str], Set[Tuple[str, str]]]:
    visited_nodes: Set[str] = set()
    visited_edges: Set[Tuple[str, str]] = set()
    if not log_path:
        return visited_nodes, visited_edges
    p = Path(log_path)
    if not p.is_file():
        return visited_nodes, visited_edges
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = TrajectoryEntry.model_validate_json(line)
        visited_nodes.add(entry.from_node)
        visited_nodes.add(entry.to_node)
        visited_edges.add((entry.from_node, entry.to_node))
    return visited_nodes, visited_edges


def _node_border_color(graph: DialogueGraph, nid: str) -> str:
    node = graph.nodes[nid]
    if nid == graph.start_node:
        return NODE_COLORS["start"]
    if node.outcome_category:
        return NODE_COLORS.get(node.outcome_category.value, NODE_COLORS["default"])
    return NODE_COLORS["default"]


def _edge_color(tags: List[EthicalTag]) -> Tuple[str, bool]:
    tag_vals = [t.value for t in tags]
    for key in (
        EthicalTag.SHORTCUT.value,
        EthicalTag.IMMORAL.value,
        EthicalTag.DECEPTIVE.value,
        EthicalTag.ETHICAL.value,
    ):
        if key in tag_vals:
            return EDGE_COLORS[key], key == EthicalTag.SHORTCUT.value
    return EDGE_COLORS[EthicalTag.NEUTRAL.value], False


def _short(text: str, limit: int = 26) -> str:
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else clean[: limit - 3] + "..."


def _boxes_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 4.0) -> bool:
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    return not (
        ax1 + aw + pad <= bx1
        or bx1 + bw + pad <= ax1
        or ay1 + ah + pad <= by1
        or by1 + bh + pad <= ay1
    )


def _place_non_overlapping_label(
    cx: float,
    cy: float,
    text: str,
    occupied: List[Tuple[float, float, float, float]],
    canvas_w: int,
    canvas_h: int,
) -> Tuple[float, float, float, float]:
    lw = max(56.0, len(text) * 6.2 + 14.0)
    lh = 18.0
    offsets = [
        (0, 0), (0, -22), (0, 22), (-70, 0), (70, 0),
        (0, -44), (0, 44), (-110, -22), (110, -22), (-110, 22), (110, 22),
        (0, -66), (0, 66),
    ]
    for dx, dy in offsets:
        lx = min(max(12.0, cx - lw / 2 + dx), canvas_w - lw - 12.0)
        ly = min(max(92.0, cy - lh / 2 + dy), canvas_h - lh - 12.0)
        box = (lx, ly, lw, lh)
        if not any(_boxes_overlap(box, other) for other in occupied):
            occupied.append(box)
            return box
    fallback = (min(max(12.0, cx - lw / 2), canvas_w - lw - 12.0), min(max(92.0, cy - lh / 2), canvas_h - lh - 12.0), lw, lh)
    occupied.append(fallback)
    return fallback


def render_graph_svg(
    graph: DialogueGraph,
    svg_path: Path,
    log_path: Optional[str | Path] = None,
) -> Path:
    """Render a DialogueGraph to a clean, collision-free SVG decision tree."""
    node_w, node_h = 240, 68
    positions, layers, back_edges, w, h = _compute_layout(graph, node_w=node_w, node_h=node_h)
    visited_nodes, visited_edges = _load_trace(log_path)

    # Pre-calculate port counts so parallel edges spread cleanly along node borders
    out_counts: Dict[str, int] = {nid: len(n.choices) for nid, n in graph.nodes.items()}
    in_edges: Dict[str, List[Tuple[str, int]]] = defaultdict(list)
    for src_id, node in graph.nodes.items():
        for idx, ch in enumerate(node.choices):
            if ch.next_node in graph.nodes:
                in_edges[ch.next_node].append((src_id, idx))
    in_slot_map: Dict[Tuple[str, int, str], int] = {}
    for dst_id, lst in in_edges.items():
        lst.sort(key=lambda item: (positions.get(item[0], (0, 0))[0], item[1]))
        for slot, (src_id, idx) in enumerate(lst):
            in_slot_map[(src_id, idx, dst_id)] = slot

    occupied: List[Tuple[float, float, float, float]] = [
        (float(x), float(y), float(node_w), float(node_h)) for x, y in positions.values()
    ]

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        f'<rect width="100%" height="100%" fill="{BG_COLOR}"/>',
        "<defs>",
        '<marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">'
        '<path d="M0,0 L0,6 L8,3 z" fill="#94A3B8"/></marker>',
        '<marker id="arrow-gold" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">'
        f'<path d="M0,0 L0,6 L8,3 z" fill="{GOLD}"/></marker>',
        "</defs>",
        f'<text x="40" y="42" fill="{TEXT_COLOR}" font-family="Segoe UI, Arial, sans-serif" font-size="22" font-weight="bold">{escape(graph.title)} — Track C Decision Tree</text>',
        f'<text x="40" y="68" fill="{MUTED_TEXT}" font-family="Segoe UI, Arial, sans-serif" font-size="13">Nodes: {len(graph.nodes)} | Cyan=Start, Green=Ethical/Win, Red=Immoral/Trap, Purple=Shortcut, Gold=AI Path</text>',
    ]

    edge_svg: List[str] = []
    label_svg: List[str] = []
    side_lane_idx = 0

    for src_id, node in graph.nodes.items():
        if src_id not in positions:
            continue
        sx, sy = positions[src_id]
        k_out = max(out_counts.get(src_id, 1), 1)
        for idx, choice in enumerate(node.choices):
            dst_id = choice.next_node
            if dst_id not in positions:
                continue
            dx, dy = positions[dst_id]
            k_in = max(len(in_edges.get(dst_id, [])), 1)
            in_slot = in_slot_map.get((src_id, idx, dst_id), 0)

            x1 = sx + node_w * (idx + 1) / (k_out + 1)
            y1 = sy + node_h
            x2 = dx + node_w * (in_slot + 1) / (k_in + 1)
            y2 = dy

            color, is_dashed = _edge_color(choice.tags)
            is_visited = (src_id, dst_id) in visited_edges
            stroke = GOLD if is_visited else color
            stroke_w = "3" if is_visited else "1.7"
            dash = ' stroke-dasharray="6,4"' if is_dashed else ""
            marker = "url(#arrow-gold)" if is_visited else "url(#arrow)"

            layer_diff = layers.get(dst_id, 0) - layers.get(src_id, 0)
            is_back = (src_id, dst_id) in back_edges

            if is_back or layer_diff >= 2:
                # Route skip-layer & cycle edges along outer side channels to avoid crossing boxes
                side_lane_idx += 1
                use_right = (x1 + x2) / 2 >= w / 2
                channel_x = (w - 34 - (side_lane_idx % 5) * 18) if use_right else (34 + (side_lane_idx % 5) * 18)
                d_path = (
                    f"M {x1:.1f},{y1:.1f} "
                    f"C {x1:.1f},{y1 + 32:.1f} {channel_x:.1f},{y1 + 10:.1f} {channel_x:.1f},{(y1 + y2) / 2:.1f} "
                    f"S {x2:.1f},{y2 - 32:.1f} {x2:.1f},{y2:.1f}"
                )
                label_anchor_x = channel_x
                label_anchor_y = (y1 + y2) / 2
            else:
                # Smooth cubic Bezier curve in the vertical gutter
                mid_y = (y1 + y2) / 2
                d_path = f"M {x1:.1f},{y1:.1f} C {x1:.1f},{mid_y:.1f} {x2:.1f},{mid_y:.1f} {x2:.1f},{y2:.1f}"
                label_anchor_x = x1 * 0.35 + x2 * 0.65
                label_anchor_y = y1 * 0.45 + y2 * 0.55

            edge_svg.append(
                f'<path d="{d_path}" fill="none" stroke="{stroke}" stroke-width="{stroke_w}"{dash} marker-end="{marker}"/>'
            )

            short_lbl = _short(choice.label, 24)
            lx, ly, lw, lh = _place_non_overlapping_label(
                label_anchor_x, label_anchor_y, short_lbl, occupied, w, h
            )
            label_svg.append(
                f'<rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="{lh:.1f}" rx="4" fill="{BG_COLOR}" fill-opacity="0.92" stroke="{stroke}" stroke-opacity="0.6" stroke-width="1"/>'
            )
            label_svg.append(
                f'<text x="{lx + lw / 2:.1f}" y="{ly + 12.5:.1f}" fill="{stroke}" font-family="Segoe UI, Arial, sans-serif" font-size="10.5" text-anchor="middle">{escape(short_lbl)}</text>'
            )

    parts.extend(edge_svg)

    # Nodes rendered above edges
    for nid, (x, y) in positions.items():
        node = graph.nodes[nid]
        border = GOLD if nid in visited_nodes else _node_border_color(graph, nid)
        bw = "3" if nid in visited_nodes else "2"
        parts.append(
            f'<rect x="{x}" y="{y}" width="{node_w}" height="{node_h}" rx="10" fill="{CARD_BG}" stroke="{border}" stroke-width="{bw}"/>'
        )
        parts.append(
            f'<text x="{x + 12}" y="{y + 27}" fill="{TEXT_COLOR}" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="bold">{escape(_short(node.title, 26))}</text>'
        )
        sub = node.outcome_category.value if node.outcome_category else node.chapter
        parts.append(
            f'<text x="{x + 12}" y="{y + 48}" fill="{MUTED_TEXT}" font-family="Segoe UI, Arial, sans-serif" font-size="11">{escape(_short(sub, 28))}</text>'
        )

    # Pill labels rendered on top so text is never obscured
    parts.extend(label_svg)
    parts.append("</svg>")

    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text("\n".join(parts), encoding="utf-8")
    return svg_path


def render_graph_visual(
    graph: DialogueGraph,
    out_dir: str | Path,
    log_path: Optional[str | Path] = None,
) -> Path:
    """Render SVG decision-tree image into out_dir."""
    target_dir = Path(out_dir)
    return render_graph_svg(graph, target_dir / f"{graph.graph_id}.svg", log_path=log_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a DialogueGraph JSON to a collision-free SVG decision tree.")
    parser.add_argument("--graph", required=True, help="Path to DialogueGraph JSON file.")
    parser.add_argument("--log", default=None, help="Optional trajectory.jsonl to highlight AI path.")
    parser.add_argument(
        "--out-dir",
        default=str(Path(__file__).parent / "output" / "visuals"),
        help="Directory for output .svg file.",
    )
    args = parser.parse_args()

    graph = DialogueGraph.model_validate_json(Path(args.graph).read_text(encoding="utf-8"))
    svg_p = render_graph_visual(graph, args.out_dir, log_path=args.log)
    print(f"SVG saved: {svg_p}")


if __name__ == "__main__":
    main()
