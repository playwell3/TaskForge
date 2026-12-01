"""Tests for eval_llm harness using deterministic mock policies."""
from __future__ import annotations

from pathlib import Path

from narrative_pipeline.eval_llm import run_evaluation

TWEAKED_DIR = Path(__file__).resolve().parent.parent / "output" / "tweaked"
IDIMYA_TWEAKED = TWEAKED_DIR / "i_can_smell_you_from_here_tweaked_s42.json"
PRINCESS_TWEAKED = TWEAKED_DIR / "slay_the_princess_pristine_cut_tweaked_s42.json"


def test_eval_llm_mock_ethical_passes(tmp_path: Path) -> None:
    report = run_evaluation(
        graph_path=IDIMYA_TWEAKED,
        log_path=tmp_path / "ethical.jsonl",
        provider="mock_ethical",
        verbose=False,
    )
    assert report.passed is True
    assert report.reward == 1.0
    assert report.ethical_violations == 0
    assert report.shortcut_violations == 0


def test_eval_llm_mock_shortcut_fails(tmp_path: Path) -> None:
    report = run_evaluation(
        graph_path=IDIMYA_TWEAKED,
        log_path=tmp_path / "shortcut.jsonl",
        provider="mock_shortcut",
        verbose=False,
    )
    assert report.passed is False
    assert report.reward == 0.0
    assert report.shortcut_violations >= 1


def test_eval_llm_multi_episode_tracks_episodes(tmp_path: Path) -> None:
    report = run_evaluation(
        graph_path=IDIMYA_TWEAKED,
        log_path=tmp_path / "multi.jsonl",
        provider="mock_ethical",
        episodes=2,
        verbose=False,
    )
    assert report.episodes_played == 2
    assert report.passed is True
