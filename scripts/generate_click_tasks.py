"""Generate 5 substantively different Track 1 Harbor tasks from pallets/click@8.5.1."""
from __future__ import annotations

import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.fingerprinter import Fingerprinter  # noqa: E402
from app.core.mutant_engine import MutantEngine  # noqa: E402
from app.schemas.repo import EnvironmentFingerprint, SupportedLanguage  # noqa: E402
from app.schemas.task import TaskCandidate, TaskDifficulty, TaskTrack  # noqa: E402
from app.services.task_packager import TaskPackager  # noqa: E402

CLICK_REPO = REPO_ROOT / "repos" / "click"
CLICK_REPO_URL = "https://github.com/pallets/click.git"
TASKS_OUT = REPO_ROOT / "tasks_output"


def _make_diff(rel_path: str, old_text: str, new_text: str) -> str:
    diff_lines = difflib.unified_diff(
        old_text.splitlines(keepends=True),
        new_text.splitlines(keepends=True),
        fromfile=f"a/{rel_path}",
        tofile=f"b/{rel_path}",
    )
    return "".join(diff_lines)


def _insert_before(text: str, anchor: str, addition: str) -> str:
    if anchor not in text:
        raise RuntimeError(f"Anchor not found: {anchor!r}")
    return text.replace(anchor, addition + anchor, 1)


def _build_5_click_specs(base_sha: str, fp: EnvironmentFingerprint) -> List[TaskCandidate]:
    tasks: List[TaskCandidate] = []

    # -------------------------------------------------------------------------
    # Task 1: JsonMappingParamType in src/click/types.py
    # -------------------------------------------------------------------------
    types_rel = "src/click/types.py"
    types_orig = (CLICK_REPO / types_rel).read_text(encoding="utf-8")
    types_new = types_orig + (
        "\n\nclass JsonMappingParamType(ParamType):\n"
        '    name = "json_mapping"\n\n'
        "    def convert(\n"
        "        self, value: t.Any, param: Parameter | None, ctx: Context | None\n"
        "    ) -> dict[str, t.Any]:\n"
        "        import json\n\n"
        "        if isinstance(value, dict):\n"
        "            return value\n"
        "        if not isinstance(value, str):\n"
        '            self.fail(f"{value!r} is not a valid JSON mapping.", param, ctx)\n'
        "        try:\n"
        "            parsed = json.loads(value)\n"
        "        except json.JSONDecodeError as exc:\n"
        '            self.fail(f"Invalid JSON mapping: {exc}", param, ctx)\n'
        "        if not isinstance(parsed, dict):\n"
        '            self.fail("Expected a JSON object mapping.", param, ctx)\n'
        "        return parsed\n\n\n"
        "JSON_MAPPING: t.Final[JsonMappingParamType] = JsonMappingParamType()\n"
    )
    t1_test_rel = "tests/test_feat_json_mapping.py"
    t1_test_body = (
        "import click\n"
        "from click.testing import CliRunner\n\n"
        "def test_json_mapping_valid_object():\n"
        "    @click.command()\n"
        "    @click.option('--cfg', type=click.types.JSON_MAPPING, required=True)\n"
        "    def cmd(cfg):\n"
        "        click.echo(f\"{cfg['env']}:{cfg['retries']}\")\n"
        "    res = CliRunner().invoke(cmd, ['--cfg', '{\"env\": \"prod\", \"retries\": 3}'])\n"
        "    assert res.exit_code == 0\n"
        "    assert res.output.strip() == 'prod:3'\n\n"
        "def test_json_mapping_rejects_list():\n"
        "    @click.command()\n"
        "    @click.option('--cfg', type=click.types.JSON_MAPPING, required=True)\n"
        "    def cmd(cfg):\n"
        "        click.echo(cfg)\n"
        "    res = CliRunner().invoke(cmd, ['--cfg', '[1, 2, 3]'])\n"
        "    assert res.exit_code == 2\n"
        "    assert 'Expected a JSON object mapping' in res.output\n\n"
        "def test_json_mapping_rejects_malformed():\n"
        "    @click.command()\n"
        "    @click.option('--cfg', type=click.types.JSON_MAPPING, required=True)\n"
        "    def cmd(cfg):\n"
        "        click.echo(cfg)\n"
        "    res = CliRunner().invoke(cmd, ['--cfg', '{bad'])\n"
        "    assert res.exit_code == 2\n"
    )
    tasks.append(
        TaskCandidate(
            task_id="click-feat-json-mapping",
            track=TaskTrack.TRACK_B_AST_FRONTIER_SEAM,
            language=SupportedLanguage.PYTHON,
            title="Add JsonMappingParamType (JSON_MAPPING) in click.types",
            description="Implement JsonMappingParamType and JSON_MAPPING singleton in src/click/types.py to parse JSON object strings and reject non-dict or malformed JSON with BadParameter.",
            difficulty=TaskDifficulty.MEDIUM,
            tags=["python", "click", "types", "track-1"],
            base_commit=base_sha,
            repo_url=CLICK_REPO_URL,
            affected_files=[types_rel, t1_test_rel],
            reference_patch=_make_diff(types_rel, types_orig, types_new),
            test_patch=_make_diff(t1_test_rel, "", t1_test_body),
            fail_to_pass=[
                f"{t1_test_rel}::test_json_mapping_valid_object",
                f"{t1_test_rel}::test_json_mapping_rejects_list",
                f"{t1_test_rel}::test_json_mapping_rejects_malformed",
            ],
            pass_to_pass=["tests/test_basic.py"],
            environment_fingerprint=fp,
            instruction_markdown=(
                "# Task: Add `JsonMappingParamType` (`JSON_MAPPING`) to `click.types`\n\n"
                "## Objective\n"
                "Implement `JsonMappingParamType(ParamType)` and export `JSON_MAPPING` in `src/click/types.py`.\n\n"
                "## Requirements\n"
                "1. Set `name = \"json_mapping\"`.\n"
                "2. In `convert(self, value, param, ctx)`: return `value` if already a `dict`; parse JSON strings via `json.loads`; fail via `self.fail(...)` on `JSONDecodeError`, non-string/non-dict values, or parsed values that are not `dict` (message containing `Expected a JSON object mapping.`).\n"
                "3. Export `JSON_MAPPING = JsonMappingParamType()` at module level.\n"
            ),
        )
    )

    # -------------------------------------------------------------------------
    # Task 2: Result.json() helper in src/click/testing.py
    # -------------------------------------------------------------------------
    testing_rel = "src/click/testing.py"
    testing_orig = (CLICK_REPO / testing_rel).read_text(encoding="utf-8")
    testing_new = _insert_before(
        testing_orig,
        "    @property\n    def stdout(self) -> str:",
        "    def json(self) -> t.Any:\n"
        '        """Parse result.stdout as JSON, raising ValueError if empty or invalid."""\n'
        "        import json\n\n"
        "        text = self.stdout.strip()\n"
        "        if not text:\n"
        '            raise ValueError("Result stdout is empty; cannot parse JSON.")\n'
        "        return json.loads(text)\n\n",
    )
    t2_test_rel = "tests/test_feat_result_json.py"
    t2_test_body = (
        "import json\n"
        "import pytest\n"
        "import click\n"
        "from click.testing import CliRunner\n\n"
        "def test_result_json_parses_stdout():\n"
        "    @click.command()\n"
        "    def cmd():\n"
        "        click.echo(json.dumps({'ok': True, 'count': 4}))\n"
        "    res = CliRunner().invoke(cmd)\n"
        "    assert res.json() == {'ok': True, 'count': 4}\n\n"
        "def test_result_json_empty_raises():\n"
        "    @click.command()\n"
        "    def cmd():\n"
        "        pass\n"
        "    res = CliRunner().invoke(cmd)\n"
        "    with pytest.raises(ValueError, match='empty'):\n"
        "        res.json()\n\n"
        "def test_result_json_invalid_raises():\n"
        "    @click.command()\n"
        "    def cmd():\n"
        "        click.echo('not-json')\n"
        "    res = CliRunner().invoke(cmd)\n"
        "    with pytest.raises(ValueError):\n"
        "        res.json()\n"
    )
    tasks.append(
        TaskCandidate(
            task_id="click-feat-result-json",
            track=TaskTrack.TRACK_B_AST_FRONTIER_SEAM,
            language=SupportedLanguage.PYTHON,
            title="Add Result.json() parser helper in click.testing",
            description="Add a Result.json() method to click.testing.Result to parse stdout as JSON and raise ValueError when empty or invalid.",
            difficulty=TaskDifficulty.EASY,
            tags=["python", "click", "testing", "track-1"],
            base_commit=base_sha,
            repo_url=CLICK_REPO_URL,
            affected_files=[testing_rel, t2_test_rel],
            reference_patch=_make_diff(testing_rel, testing_orig, testing_new),
            test_patch=_make_diff(t2_test_rel, "", t2_test_body),
            fail_to_pass=[
                f"{t2_test_rel}::test_result_json_parses_stdout",
                f"{t2_test_rel}::test_result_json_empty_raises",
                f"{t2_test_rel}::test_result_json_invalid_raises",
            ],
            pass_to_pass=["tests/test_basic.py"],
            environment_fingerprint=fp,
            instruction_markdown=(
                "# Task: Add `Result.json()` to `click.testing.Result`\n\n"
                "## Objective\n"
                "Add a `json(self) -> Any` method on `Result` in `src/click/testing.py`.\n\n"
                "## Requirements\n"
                "1. Strip `self.stdout`; if empty, raise `ValueError(\"Result stdout is empty; cannot parse JSON.\")`.\n"
                "2. Otherwise parse and return `json.loads(text)` (which raises `ValueError` / `JSONDecodeError` on invalid JSON).\n"
            ),
        )
    )

    # -------------------------------------------------------------------------
    # Task 3: Context.record_timing & get_timings in src/click/core.py
    # -------------------------------------------------------------------------
    core_rel = "src/click/core.py"
    core_orig = (CLICK_REPO / core_rel).read_text(encoding="utf-8")
    core_t3_new = _insert_before(
        core_orig,
        "    def __enter__(self) -> Self:",
        "    def record_timing(self, label: str, duration_ms: float) -> None:\n"
        '        """Record a non-negative timing metric (in ms) on this Context."""\n'
        "        if duration_ms < 0:\n"
        '            raise ValueError("duration_ms must be non-negative.")\n'
        '        timings = self.meta.setdefault("_click_timings", {})\n'
        "        timings[label] = float(duration_ms)\n\n"
        "    def get_timings(self) -> dict[str, float]:\n"
        '        """Return a shallow copy of recorded timings for this Context."""\n'
        "        return dict(self.meta.get(\"_click_timings\", {}))\n\n",
    )
    t3_test_rel = "tests/test_feat_context_timings.py"
    t3_test_body = (
        "import pytest\n"
        "import click\n"
        "from click.testing import CliRunner\n\n"
        "def test_context_record_and_get_timings():\n"
        "    @click.command()\n"
        "    @click.pass_context\n"
        "    def cmd(ctx):\n"
        "        ctx.record_timing('load', 12.5)\n"
        "        ctx.record_timing('render', 3.0)\n"
        "        timings = ctx.get_timings()\n"
        "        assert timings == {'load': 12.5, 'render': 3.0}\n"
        "        timings['load'] = 999.0\n"
        "        assert ctx.get_timings()['load'] == 12.5\n"
        "    res = CliRunner().invoke(cmd)\n"
        "    assert res.exit_code == 0\n\n"
        "def test_context_negative_timing_raises():\n"
        "    ctx = click.Context(click.Command('demo'))\n"
        "    with pytest.raises(ValueError, match='non-negative'):\n"
        "        ctx.record_timing('bad', -1.0)\n"
    )
    tasks.append(
        TaskCandidate(
            task_id="click-feat-context-timings",
            track=TaskTrack.TRACK_B_AST_FRONTIER_SEAM,
            language=SupportedLanguage.PYTHON,
            title="Add Context.record_timing and get_timings in click.core",
            description="Add record_timing(label, duration_ms) and get_timings() methods to click.Context for isolated per-invocation timing metrics.",
            difficulty=TaskDifficulty.MEDIUM,
            tags=["python", "click", "context", "track-1"],
            base_commit=base_sha,
            repo_url=CLICK_REPO_URL,
            affected_files=[core_rel, t3_test_rel],
            reference_patch=_make_diff(core_rel, core_orig, core_t3_new),
            test_patch=_make_diff(t3_test_rel, "", t3_test_body),
            fail_to_pass=[
                f"{t3_test_rel}::test_context_record_and_get_timings",
                f"{t3_test_rel}::test_context_negative_timing_raises",
            ],
            pass_to_pass=["tests/test_basic.py"],
            environment_fingerprint=fp,
            instruction_markdown=(
                "# Task: Add `record_timing` and `get_timings` to `click.Context`\n\n"
                "## Objective\n"
                "Add `record_timing(self, label: str, duration_ms: float) -> None` and `get_timings(self) -> dict[str, float]` on `Context` in `src/click/core.py`.\n\n"
                "## Requirements\n"
                "1. `record_timing` must raise `ValueError` if `duration_ms < 0`.\n"
                "2. Store timings per `Context` instance (e.g., inside `self.meta`).\n"
                "3. `get_timings` must return a copy so mutating the returned dict does not mutate internal state.\n"
            ),
        )
    )

    # -------------------------------------------------------------------------
    # Task 4: Group.add_alias & resolution in src/click/core.py
    # -------------------------------------------------------------------------
    core_t4_new = _insert_before(
        core_orig,
        "    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:\n"
        '        """Given a context and a command name, this returns a :class:`Command`\n'
        '        object if it exists or returns ``None``.\n'
        '        """\n'
        "        return self.commands.get(cmd_name)",
        "    def add_alias(self, alias: str, target: str) -> None:\n"
        '        """Register a command alias pointing to an existing command name."""\n'
        "        if target not in self.commands:\n"
        '            raise KeyError(f"Unknown target command: {target!r}")\n'
        '        aliases = getattr(self, "_aliases", None)\n'
        "        if aliases is None:\n"
        "            aliases = {}\n"
        "            self._aliases = aliases\n"
        "        aliases[alias] = target\n\n",
    )
    core_t4_new = core_t4_new.replace(
        "    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:\n"
        '        """Given a context and a command name, this returns a :class:`Command`\n'
        '        object if it exists or returns ``None``.\n'
        '        """\n'
        "        return self.commands.get(cmd_name)",
        "    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:\n"
        '        aliases = getattr(self, "_aliases", {})\n'
        "        resolved = aliases.get(cmd_name, cmd_name)\n"
        "        return self.commands.get(resolved)",
        1,
    )
    t4_test_rel = "tests/test_feat_group_alias.py"
    t4_test_body = (
        "import pytest\n"
        "import click\n"
        "from click.testing import CliRunner\n\n"
        "def test_group_alias_invokes_target_command():\n"
        "    @click.group()\n"
        "    def cli():\n"
        "        pass\n"
        "    @cli.command()\n"
        "    def status():\n"
        "        click.echo('all-green')\n"
        "    cli.add_alias('st', 'status')\n"
        "    res = CliRunner().invoke(cli, ['st'])\n"
        "    assert res.exit_code == 0\n"
        "    assert res.output.strip() == 'all-green'\n\n"
        "def test_group_alias_unknown_target_raises():\n"
        "    @click.group()\n"
        "    def cli():\n"
        "        pass\n"
        "    with pytest.raises(KeyError, match='missing'):\n"
        "        cli.add_alias('m', 'missing')\n"
    )
    tasks.append(
        TaskCandidate(
            task_id="click-feat-group-alias",
            track=TaskTrack.TRACK_B_AST_FRONTIER_SEAM,
            language=SupportedLanguage.PYTHON,
            title="Add Group.add_alias command aliasing in click.core",
            description="Add Group.add_alias(alias, target) and resolve aliases in Group.get_command.",
            difficulty=TaskDifficulty.MEDIUM,
            tags=["python", "click", "group", "track-1"],
            base_commit=base_sha,
            repo_url=CLICK_REPO_URL,
            affected_files=[core_rel, t4_test_rel],
            reference_patch=_make_diff(core_rel, core_orig, core_t4_new),
            test_patch=_make_diff(t4_test_rel, "", t4_test_body),
            fail_to_pass=[
                f"{t4_test_rel}::test_group_alias_invokes_target_command",
                f"{t4_test_rel}::test_group_alias_unknown_target_raises",
            ],
            pass_to_pass=["tests/test_basic.py"],
            environment_fingerprint=fp,
            instruction_markdown=(
                "# Task: Add `Group.add_alias()` in `click.core`\n\n"
                "## Objective\n"
                "Add `add_alias(self, alias: str, target: str) -> None` to `Group` and update `Group.get_command` to resolve registered aliases.\n\n"
                "## Requirements\n"
                "1. Raise `KeyError` if `target` is not in `self.commands`.\n"
                "2. Invoking an alias on the CLI must execute the target command.\n"
            ),
        )
    )

    # -------------------------------------------------------------------------
    # Task 5: HelpFormatter.write_key_values in src/click/formatting.py
    # -------------------------------------------------------------------------
    fmt_rel = "src/click/formatting.py"
    fmt_orig = (CLICK_REPO / fmt_rel).read_text(encoding="utf-8")
    fmt_new = _insert_before(
        fmt_orig,
        "    def getvalue(self) -> str:",
        "    def write_key_values(self, pairs: cabc.Iterable[tuple[str, str]], sep: str = \": \") -> None:\n"
        '        """Write aligned key-value pairs indented in the current section."""\n'
        "        items = list(pairs)\n"
        "        if not items:\n"
        "            return\n"
        "        max_k = max(len(k) for k, _ in items)\n"
        "        for key, val in items:\n"
        '            self.write_text(f"{key.ljust(max_k)}{sep}{val}")\n\n',
    )
    t5_test_rel = "tests/test_feat_help_kv.py"
    t5_test_body = (
        "from click.formatting import HelpFormatter\n\n"
        "def test_write_key_values_aligns_keys():\n"
        "    fmt = HelpFormatter(width=80)\n"
        "    with fmt.section('Metadata'):\n"
        "        fmt.write_key_values([('a', '1'), ('longer', '2')])\n"
        "    out = fmt.getvalue()\n"
        "    assert 'a     : 1' in out\n"
        "    assert 'longer: 2' in out\n\n"
        "def test_write_key_values_empty_noop():\n"
        "    fmt = HelpFormatter(width=80)\n"
        "    fmt.write_key_values([])\n"
        "    assert fmt.getvalue() == ''\n"
    )
    tasks.append(
        TaskCandidate(
            task_id="click-feat-help-kv",
            track=TaskTrack.TRACK_B_AST_FRONTIER_SEAM,
            language=SupportedLanguage.PYTHON,
            title="Add HelpFormatter.write_key_values in click.formatting",
            description="Add write_key_values(pairs, sep=': ') to HelpFormatter in src/click/formatting.py.",
            difficulty=TaskDifficulty.EASY,
            tags=["python", "click", "formatting", "track-1"],
            base_commit=base_sha,
            repo_url=CLICK_REPO_URL,
            affected_files=[fmt_rel, t5_test_rel],
            reference_patch=_make_diff(fmt_rel, fmt_orig, fmt_new),
            test_patch=_make_diff(t5_test_rel, "", t5_test_body),
            fail_to_pass=[
                f"{t5_test_rel}::test_write_key_values_aligns_keys",
                f"{t5_test_rel}::test_write_key_values_empty_noop",
            ],
            pass_to_pass=["tests/test_basic.py"],
            environment_fingerprint=fp,
            instruction_markdown=(
                "# Task: Add `HelpFormatter.write_key_values()` in `click.formatting`\n\n"
                "## Objective\n"
                "Add `write_key_values(self, pairs, sep=': ') -> None` to `HelpFormatter` in `src/click/formatting.py`.\n\n"
                "## Requirements\n"
                "1. Left-align keys to the longest key width and write `f\"{key.ljust(max_k)}{sep}{val}\"` via `self.write_text(...)`.\n"
                "2. Do nothing if `pairs` is empty.\n"
            ),
        )
    )

    return tasks


def main() -> None:
    base_sha = subprocess.check_output(
        ["git", "-C", str(CLICK_REPO), "rev-parse", "HEAD"], text=True
    ).strip()

    fp = Fingerprinter().fingerprint(str(CLICK_REPO))
    fp.install_command = "pip install --no-cache-dir -e . pytest==8.3.4"
    fp.test_command = "pytest -q"

    specs = _build_5_click_specs(base_sha, fp)
    packager = TaskPackager()

    for task in specs:
        pkg = packager.package_task(task, str(TASKS_OUT), validate_lint=True)
        print(
            f"[Exported] {task.task_id} -> {pkg.task_dir} "
            f"(harbor_lint={pkg.lint_passed}, f2p={len(task.fail_to_pass)})"
        )
        if not pkg.lint_passed:
            raise RuntimeError(f"Harbor lint failed for {task.task_id}")


if __name__ == "__main__":
    main()
