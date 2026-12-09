"""The self-contained artifact copy of a Study (#21)."""

from scripts.study_artifact import REPO_URL, build

STUDY = """<html><head><link rel="stylesheet" href="../assets/lesson.css"></head>
<body>
<a href="0001-tokens.html">Study 1</a>
<a href="../reference/tokens.html#top">ref</a>
<a href="https://example.com/x">out</a>
<a href="#objective">here</a>
<script src="../assets/quiz.js"></script>
<script defer src="../assets/cost.js"></script>
</body></html>
"""


def make_repo(tmp_path):
    ws = tmp_path / "learning" / "t"
    (ws / "studies").mkdir(parents=True)
    (ws / "assets").mkdir()
    (ws / "assets" / "lesson.css").write_text("body { color: red; }")
    (ws / "assets" / "quiz.js").write_text("var s = '</script>';")
    (ws / "assets" / "cost.js").write_text("cost();")
    study = ws / "studies" / "0002-loop.html"
    study.write_text(STUDY)
    return study


def test_assets_are_inlined(tmp_path):
    html = build(make_repo(tmp_path), tmp_path)
    assert "../assets/" not in html
    assert "<style>\nbody { color: red; }\n</style>" in html
    assert "<script defer>\ncost();\n</script>" in html
    assert "var s = '<\\/script>';" in html


def test_relative_links_point_at_github(tmp_path):
    html = build(make_repo(tmp_path), tmp_path)
    assert f'href="{REPO_URL}/learning/t/studies/0001-tokens.html"' in html
    assert f'href="{REPO_URL}/learning/t/reference/tokens.html#top"' in html


def test_absolute_and_anchor_links_are_kept(tmp_path):
    html = build(make_repo(tmp_path), tmp_path)
    assert 'href="https://example.com/x"' in html
    assert 'href="#objective"' in html
