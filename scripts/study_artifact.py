"""Build the self-contained copy of a Study that is published as its artifact (#21).

A Study in `learning/<theme>/studies/` loads the workspace's shared CSS and JS
from `../assets/` and links to sibling Studies and `../reference/` pages. An
artifact is a single page, so this inlines every `../assets/` stylesheet and
script and points the other relative links at the file on GitHub (`main`). The
repo file stays the source; rebuild and republish after any fix.

    python -m scripts.study_artifact learning/<theme>/studies/<study>.html OUT.html
"""

import re
import sys
from pathlib import Path

REPO_URL = "https://github.com/bradleyboehmke/ai-engineering-notes/blob/main"
REPO = Path(__file__).resolve().parent.parent

STYLESHEET = re.compile(r'<link\b[^>]*\bhref="(\.\./assets/[^"]+\.css)"[^>]*>')
SCRIPT = re.compile(r'<script\b([^>]*)\bsrc="(\.\./assets/[^"]+\.js)"([^>]*)>\s*</script>')
RELATIVE_HREF = re.compile(r'href="(?!https?:|mailto:|#|data:)([^"#]+)(#[^"]*)?"')


def build(study: Path, repo: Path = REPO) -> str:
    """The Study's HTML with assets inlined and relative links made absolute."""
    study = study.resolve()
    html = study.read_text()

    def css(m: re.Match) -> str:
        return "<style>\n" + (study.parent / m.group(1)).resolve().read_text() + "\n</style>"

    def js(m: re.Match) -> str:
        attrs = (m.group(1) + m.group(3)).strip()
        code = (study.parent / m.group(2)).resolve().read_text()
        # A literal "</script" inside inlined code would end the element early.
        code = code.replace("</script", "<\\/script")
        return f"<script{' ' + attrs if attrs else ''}>\n{code}\n</script>"

    def href(m: re.Match) -> str:
        target = (study.parent / m.group(1)).resolve()
        rel = target.relative_to(repo.resolve()).as_posix()
        return f'href="{REPO_URL}/{rel}{m.group(2) or ""}"'

    html = STYLESHEET.sub(css, html)
    html = SCRIPT.sub(js, html)
    return RELATIVE_HREF.sub(href, html)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    Path(argv[1]).write_text(build(Path(argv[0])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
