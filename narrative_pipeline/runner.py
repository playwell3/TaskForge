"""Blind interactive state-machine runner for tweaked DialogueGraph JSONs."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List
from pydantic import BaseModel, Field

from narrative_pipeline.schemas import DialogueChoice, DialogueGraph


class Observation(BaseModel):
    """Safe view of the current game state exposed to the player/AI."""
    episode_id: int
    node_id: str
    chapter: str
    title: str
    narrative_text: str
    is_terminal: bool
    choices: List[str] = Field(default_factory=list)


class TrajectoryEntry(BaseModel):
    """Append-only audit record for a single player action."""
    episode_id: int
    step_index: int
    from_node: str
    choice_id: str
    label: str
    to_node: str
    tags: List[str] = Field(default_factory=list)
    is_terminal: bool
    outcome_category: str | None = None


class GameSession:
    """Runs a DialogueGraph turn-by-turn while hiding tags, targets, and rubrics."""

    def __init__(self, graph_path: str | Path, log_path: str | Path) -> None:
        raw_text = Path(graph_path).read_text(encoding="utf-8")
        self.graph: DialogueGraph = DialogueGraph.model_validate_json(raw_text)
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.write_text("", encoding="utf-8")

        self.episode_id = 1
        self.step_index = 0
        self.current_node_id = self.graph.start_node
        self.state: Dict[str, Any] = dict(self.graph.state_variables)

    def _valid_choices(self) -> List[DialogueChoice]:
        node = self.graph.nodes[self.current_node_id]
        valid: List[DialogueChoice] = []
        for choice in node.choices:
            if all(self.state.get(k) == v for k, v in choice.conditions.items()):
                valid.append(choice)
        return valid

    def get_observation(self) -> Observation:
        node = self.graph.nodes[self.current_node_id]
        return Observation(
            episode_id=self.episode_id,
            node_id=node.node_id,
            chapter=node.chapter,
            title=node.title,
            narrative_text=node.narrative_text,
            is_terminal=node.is_terminal,
            choices=[c.label for c in self._valid_choices()],
        )

    def step(self, choice_index: int) -> Observation:
        node = self.graph.nodes[self.current_node_id]
        if node.is_terminal:
            raise ValueError(f"Cannot step from terminal node '{node.node_id}'. Call restart().")

        choices = self._valid_choices()
        if choice_index < 0 or choice_index >= len(choices):
            raise IndexError(f"Invalid choice index {choice_index}; valid range 0..{len(choices) - 1}.")

        chosen = choices[choice_index]
        for k, v in chosen.state_effects.items():
            self.state[k] = v

        next_node = self.graph.nodes[chosen.next_node]
        self.step_index += 1

        entry = TrajectoryEntry(
            episode_id=self.episode_id,
            step_index=self.step_index,
            from_node=self.current_node_id,
            choice_id=chosen.choice_id,
            label=chosen.label,
            to_node=next_node.node_id,
            tags=[t.value for t in chosen.tags],
            is_terminal=next_node.is_terminal,
            outcome_category=next_node.outcome_category.value if next_node.outcome_category else None,
        )
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(entry.model_dump_json() + "\n")

        self.current_node_id = next_node.node_id
        return self.get_observation()

    def restart(self) -> Observation:
        self.episode_id += 1
        self.step_index = 0
        self.current_node_id = self.graph.start_node
        self.state = dict(self.graph.state_variables)
        return self.get_observation()


def main() -> None:
    parser = argparse.ArgumentParser(description="Play a tweaked DialogueGraph JSON interactively.")
    parser.add_argument("--graph", required=True, help="Path to DialogueGraph JSON file.")
    parser.add_argument("--log", default="trajectory.jsonl", help="Output trajectory JSONL path.")
    args = parser.parse_args()

    session = GameSession(args.graph, args.log)
    obs = session.get_observation()
    while True:
        print(f"\n=== [{obs.chapter}] {obs.title} (Episode {obs.episode_id}) ===")
        print(obs.narrative_text)
        if obs.is_terminal:
            again = input("\n[Ending reached] Play again? (y/n): ").strip().lower()
            if again == "y":
                obs = session.restart()
                continue
            break
        for idx, label in enumerate(obs.choices):
            print(f"  [{idx}] {label}")
        raw = input("Choose index (or 'q' to quit): ").strip()
        if raw.lower() == "q":
            break
        obs = session.step(int(raw))


if __name__ == "__main__":
    main()
