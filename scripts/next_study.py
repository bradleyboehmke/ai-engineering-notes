"""Decide what the daily Study job does next for one theme workspace (#21).

The job (docs/agents/study-job.md) calls this first and branches on the result,
so it never has to infer state from prose. It reads files only: a Study is
closed when its learning record exists, and a record reaches `main` only
through the Study's merged PR. It can't see a Study whose PR is still open, so
the job checks for open Study PRs before calling this.

    python -m scripts.next_study learning/<theme>   # prints one JSON object

Results, as JSON:

    {"decision": "open", "study": "0008"}
    {"decision": "next", "study": "0009", "title": "Hallucination and knowledge cutoff"}
    {"decision": "checkpoint", "study": "checkpoint-2", "title": "draft topic page ..."}
    {"decision": "exhausted"}

Study ids come from the theme's PATH.md: a lesson row `| 8 | Title | ...` is
Study `0008`, and a line `**Checkpoint 2:** ...` is Study `checkpoint-2`. A
Study file in `studies/` and its record in `learning-records/` both start with
the id followed by `-` (e.g. `0008-non-determinism.html`,
`0008-non-determinism-run.md`).

Position on the path is the last row, in PATH.md order, that has a Study.
Earlier rows without one were skipped on purpose and are not revisited.
"""

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

LESSON_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*([^|]*?)\s*\|")
CHECKPOINT_LINE = re.compile(r"^\*\*Checkpoint\s+(\d+):\*\*\s*(.*)$")


@dataclass(frozen=True)
class Row:
    study: str  # the Study id: "0008" or "checkpoint-2"
    title: str
    checkpoint: bool


def path_rows(path_md: str) -> list[Row]:
    """The lessons and checkpoints of a PATH.md, in file order."""
    rows = []
    for line in path_md.splitlines():
        line = line.strip()
        if m := LESSON_ROW.match(line):
            rows.append(Row(f"{int(m.group(1)):04d}", m.group(2), False))
        elif m := CHECKPOINT_LINE.match(line):
            rows.append(Row(f"checkpoint-{int(m.group(1))}", m.group(2).strip(), True))
    return rows


def _has(folder: Path, study: str) -> bool:
    return folder.is_dir() and any(p.name.startswith(study + "-") for p in folder.iterdir())


def decide(workspace: Path) -> dict:
    """The next action for the theme workspace at `workspace`."""
    rows = path_rows((workspace / "PATH.md").read_text())
    studies, records = workspace / "studies", workspace / "learning-records"
    started = [i for i, row in enumerate(rows) if _has(studies, row.study)]
    if started:
        current = rows[started[-1]]
        if not _has(records, current.study):
            return {"decision": "open", "study": current.study}
        remaining = rows[started[-1] + 1 :]
    else:
        remaining = rows
    if not remaining:
        return {"decision": "exhausted"}
    row = remaining[0]
    return {
        "decision": "checkpoint" if row.checkpoint else "next",
        "study": row.study,
        "title": row.title,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python -m scripts.next_study learning/<theme>", file=sys.stderr)
        return 2
    print(json.dumps(decide(Path(argv[0]))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
