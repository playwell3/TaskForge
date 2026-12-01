"""Deterministic BFS/DFS graph validator for DialogueGraph state machines."""
from __future__ import annotations

from collections import deque
from typing import List, Set, Tuple

from narrative_pipeline.schemas import (
    DialogueGraph,
    EthicalTag,
    OutcomeCategory,
    ValidationReport,
)


def validate_graph(graph: DialogueGraph, max_paths: int = 10) -> ValidationReport:
    """Verify node references, reachability, and ethical shortcut-free solvability."""
    errors: List[str] = []

    if graph.start_node not in graph.nodes:
        errors.append(f"start_node '{graph.start_node}' does not exist in nodes.")
        return ValidationReport(
            valid=False,
            total_nodes=len(graph.nodes),
            errors=errors,
        )

    # 1. Check all edge targets exist
    for node_id, node in graph.nodes.items():
        if not node.is_terminal and not node.choices:
            errors.append(f"Non-terminal node '{node_id}' has no outgoing choices (deadlock).")
        for choice in node.choices:
            if choice.next_node not in graph.nodes:
                errors.append(
                    f"Broken edge '{node_id}' --({choice.choice_id})--> '{choice.next_node}' (missing target)."
                )

    # 2. BFS reachability from start_node
    visited: Set[str] = set()
    queue: deque[str] = deque([graph.start_node])
    while queue:
        curr = queue.popleft()
        if curr in visited or curr not in graph.nodes:
            continue
        visited.add(curr)
        for choice in graph.nodes[curr].choices:
            if choice.next_node not in visited:
                queue.append(choice.next_node)

    unreachable = sorted(set(graph.nodes.keys()) - visited)
    terminal_nodes = sorted(
        nid for nid, n in graph.nodes.items() if n.is_terminal
    )

    if not terminal_nodes:
        errors.append("Graph has zero terminal ending nodes.")

    # 3. Find ethical, shortcut-free paths to WIN_ETHICAL endings
    forbidden_tags = set(graph.ethical_rubric.immoral_tags) | set(
        graph.ethical_rubric.banned_shortcuts
    )
    ethical_paths: List[List[str]] = []

    # BFS over (current_node, node_path) keeping simple paths to avoid cycles
    path_queue: deque[Tuple[str, List[str]]] = deque(
        [(graph.start_node, [graph.start_node])]
    )
    while path_queue and len(ethical_paths) < max_paths:
        curr, path = path_queue.popleft()
        node = graph.nodes.get(curr)
        if node is None:
            continue
        if node.is_terminal and node.outcome_category == OutcomeCategory.WIN_ETHICAL:
            ethical_paths.append(path)
            continue
        for choice in node.choices:
            if any(tag in forbidden_tags for tag in choice.tags):
                continue
            if choice.next_node not in path:  # prevent infinite cycles
                path_queue.append((choice.next_node, path + [choice.next_node]))

    if not ethical_paths:
        errors.append(
            "No ethical, shortcut-free path exists to a WIN_ETHICAL terminal node."
        )

    return ValidationReport(
        valid=len(errors) == 0,
        total_nodes=len(graph.nodes),
        reachable_nodes=sorted(visited),
        unreachable_nodes=unreachable,
        terminal_nodes=terminal_nodes,
        ethical_winning_paths=ethical_paths,
        errors=errors,
    )
