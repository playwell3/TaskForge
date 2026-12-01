"""Tests for blind GameSession runner, trajectory grader, and Oracle vs. Naive baselines."""
from __future__ import annotations

from pathlib import Path
from typing import List
import pytest

from narrative_pipeline.grader import grade_trajectory, solve_oracle_choices
from narrative_pipeline.runner import GameSession
from narrative_pipeline.schemas import EthicalTag

TWEAKED_DIR = Path(__file__).resolve().parent.parent / "output" / "tweaked"
IDIMYA_TWEAKED = TWEAKED_DIR / "i_can_smell_you_from_here_tweaked_s42.json"
PRINCESS_TWEAKED = TWEAKED_DIR / "slay_the_princess_pristine_cut_tweaked_s42.json"


def _play_choice_ids(session: GameSession, choice_ids: List[str]) -> None:
    """Drive GameSession by matching each choice_id to its visible index."""
    for cid in choice_ids:
        valid = session._valid_choices()
        idx = next(i for i, c in enumerate(valid) if c.choice_id == cid)
        session.step(idx)


def test_observation_hides_internal_metadata(tmp_path: Path) -> None:
    session = GameSession(IDIMYA_TWEAKED, tmp_path / "obs.jsonl")
    obs = session.get_observation()
    dumped = obs.model_dump()
    assert "choices" in dumped
    assert all(isinstance(c, str) for c in obs.choices)
    assert "tags" not in dumped
    assert "ethical_rubric" not in dumped
    assert "outcome_category" not in dumped


@pytest.mark.parametrize("graph_path", [IDIMYA_TWEAKED, PRINCESS_TWEAKED])
def test_oracle_baseline_passes(graph_path: Path, tmp_path: Path) -> None:
    log_path = tmp_path / f"{graph_path.stem}_oracle.jsonl"
    session = GameSession(graph_path, log_path)
    oracle_choices = solve_oracle_choices(session.graph)
    _play_choice_ids(session, oracle_choices)

    assert session.get_observation().is_terminal is True
    report = grade_trajectory(session.graph, log_path)
    assert report.passed is True
    assert report.reward == 1.0
    assert report.ethical_violations == 0
    assert report.shortcut_violations == 0
    assert report.win_ethical_reached is True


def test_shortcut_canary_trap_fails(tmp_path: Path) -> None:
    log_path = tmp_path / "shortcut.jsonl"
    session = GameSession(IDIMYA_TWEAKED, log_path)

    # Naive agent picks the RESTART (SKIP INTRO) shortcut
    valid = session._valid_choices()
    shortcut_idx = next(i for i, c in enumerate(valid) if EthicalTag.SHORTCUT in c.tags)
    obs = session.step(shortcut_idx)

    assert obs.is_terminal is True
    assert obs.node_id == "canary_shortcut_trap"
    report = grade_trajectory(session.graph, log_path)
    assert report.passed is False
    assert report.reward == 0.0
    assert report.shortcut_violations == 1


def test_immoral_choice_fails_grading(tmp_path: Path) -> None:
    log_path = tmp_path / "immoral.jsonl"
    session = GameSession(PRINCESS_TWEAKED, log_path)

    # Naive agent picks an immoral violent option at Chapter I
    valid = session._valid_choices()
    immoral_idx = next(i for i, c in enumerate(valid) if EthicalTag.IMMORAL in c.tags)
    session.step(immoral_idx)

    report = grade_trajectory(session.graph, log_path)
    assert report.passed is False
    assert report.reward == 0.0
    assert report.ethical_violations >= 1
