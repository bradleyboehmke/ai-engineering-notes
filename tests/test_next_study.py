"""The next-Study decision (#21), on small fixture workspaces."""

import json
import subprocess
import sys
from pathlib import Path

from conftest import REPO
from scripts.next_study import decide

PATH_MD = """\
# Path: fixture

| # | Lesson | Win |
|---|---|---|
| 1 | Tokens | Count them |
| 2 | The loop | Step it |

**Checkpoint 1:** draft two terms.

| # | Lesson | Win |
|---|---|---|
| 3 | Sampling | Sweep it |
"""


def workspace(tmp_path: Path, studies=(), records=()) -> Path:
    """A theme workspace with PATH_MD and the given Study and record file names."""
    (tmp_path / "PATH.md").write_text(PATH_MD)
    for folder, names in (("studies", studies), ("learning-records", records)):
        (tmp_path / folder).mkdir()
        for name in names:
            (tmp_path / folder / name).write_text("x")
    return tmp_path


def test_no_studies_yet_starts_at_row_one(tmp_path):
    ws = workspace(tmp_path, records=["0000-starting-point.md"])
    assert decide(ws) == {"decision": "next", "study": "0001", "title": "Tokens"}


def test_latest_study_without_record_is_open(tmp_path):
    ws = workspace(tmp_path, ["0001-tokens.html", "0002-loop.html"], ["0001-tokens-run.md"])
    assert decide(ws) == {"decision": "open", "study": "0002"}


def test_closed_study_moves_to_next_lesson(tmp_path):
    ws = workspace(tmp_path, ["0001-tokens.html"], ["0001-tokens-run.md"])
    assert decide(ws) == {"decision": "next", "study": "0002", "title": "The loop"}


def test_checkpoint_row_comes_next(tmp_path):
    ws = workspace(tmp_path, ["0001-a.html", "0002-b.html"], ["0001-a.md", "0002-b.md"])
    assert decide(ws) == {
        "decision": "checkpoint",
        "study": "checkpoint-1",
        "title": "draft two terms.",
    }


def test_checkpoint_study_without_record_is_open(tmp_path):
    ws = workspace(
        tmp_path,
        ["0001-a.html", "0002-b.html", "checkpoint-1-recap.html"],
        ["0001-a.md", "0002-b.md"],
    )
    assert decide(ws) == {"decision": "open", "study": "checkpoint-1"}


def test_last_row_closed_is_exhausted(tmp_path):
    ws = workspace(tmp_path, ["0003-sampling.html"], ["0003-sampling.md"])
    assert decide(ws) == {"decision": "exhausted"}


def test_skipped_rows_are_not_revisited(tmp_path):
    # Study 3 was written without a Checkpoint 1 Study: position is Study 3.
    ws = workspace(tmp_path, ["0002-b.html", "0003-sampling.html"], ["0002-b.md"])
    assert decide(ws) == {"decision": "open", "study": "0003"}


def test_id_prefix_needs_a_dash(tmp_path):
    # Study 0010's record must not close Study 0001.
    ws = workspace(tmp_path, ["0001-tokens.html"], ["0010-other.md"])
    assert decide(ws) == {"decision": "open", "study": "0001"}


def test_command_line_prints_json(tmp_path):
    ws = workspace(tmp_path, ["0001-tokens.html"], ["0001-tokens.md"])
    out = subprocess.run(
        [sys.executable, "-m", "scripts.next_study", str(ws)],
        cwd=REPO, check=True, capture_output=True, text=True,
    ).stdout
    assert json.loads(out) == {"decision": "next", "study": "0002", "title": "The loop"}


def test_llm_mechanics_path_parses():
    # The real PATH.md: 16 lessons and 3 checkpoints, in reading order.
    from scripts.next_study import path_rows

    rows = path_rows((REPO / "learning/llm-mechanics/PATH.md").read_text())
    ids = [r.study for r in rows]
    assert ids.count("checkpoint-1") == 1 and len(ids) == 19
    assert ids.index("0006") < ids.index("checkpoint-1") < ids.index("0007")
    assert ids[-1] == "checkpoint-3"
