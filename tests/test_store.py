import shutil

from conftest import FIXTURE
from teachme import store


def test_load_fixture():
    c = store.load_unit(FIXTURE)
    assert c["unit"]["id"] == "demo.H1"
    assert [x["id"] for x in c["claims"]] == ["P1", "H1", "H2"]
    assert len(c["cards"]) == 2 and len(c["items"]) == 3 and len(c["sessions"]) == 1
    assert c["claims"][0]["agent"]["status"] == "verified"
    assert "\\ln" in c["items"][0]["options"][2]


def test_append_and_read_events(unit):
    assert store.read_events(unit) == []
    store.append_event(unit, {"type": "note", "text": "Ünïcode $\\lambda$", "author": "teacher"})
    store.append_event(unit, {"type": "note", "text": "second", "author": "teacher", "ts": "2026-01-01T00:00:00+00:00"})
    evs = store.read_events(unit)
    assert [e["text"] for e in evs] == ["Ünïcode $\\lambda$", "second"]
    assert evs[0]["ts"][:4].isdigit() and evs[1]["ts"] == "2026-01-01T00:00:00+00:00"
    assert list(evs[0])[:2] == ["ts", "type"]


def test_teacher_root(tmp_path):
    u = tmp_path / "proj" / "teacher" / "paper" / "M1"
    u.mkdir(parents=True)
    assert store.teacher_root(u) == (tmp_path / "proj" / "teacher").resolve()
    lone = tmp_path / "lone"
    lone.mkdir()
    assert store.teacher_root(lone) == lone.resolve()


def test_ideas_md_across_two_units(tmp_path):
    root = tmp_path / "teacher"
    a, b = root / "p" / "A", root / "p" / "B"
    for d, uid in ((a, "unit.A"), (b, "unit.B")):
        shutil.copytree(FIXTURE, d, ignore=shutil.ignore_patterns("events.jsonl"))
        (d / "unit.toml").write_text(f'id = "{uid}"\ntitle = "t"\n', encoding="utf-8")
    store.append_event(a, {"type": "idea", "id": "1", "text": "Idea from A, with $x^2$", "origin": "human",
                           "session": "S1", "step": 2, "ts": "2026-11-01T10:00:00+00:00"})
    path = store.write_ideas(a)
    assert path == root.resolve() / "ideas.md"
    store.append_event(b, {"type": "idea", "id": "2", "text": "Idea from B", "origin": "agent",
                           "ts": "2026-11-02T10:00:00+00:00"})
    store.write_ideas(b)
    text = path.read_text(encoding="utf-8")
    assert "Idea from A, with $x^2$" in text and "Idea from B" in text
    assert "2026-11-01 | unit.A | human | session S1, step 3" in text
    assert "2026-11-02 | unit.B | agent | outside a session" in text
    assert text.index("Idea from A") < text.index("Idea from B")


def test_sources_of_the_fixture():
    plain, file, web = store.sources(store.load_unit(FIXTURE))
    assert plain == {"label": "Any introductory physics textbook, chapter on radioactivity"}
    assert file["file"] == (FIXTURE / "source" / "decay_law.md").resolve() and "url" not in file
    assert web == {"label": "Wikipedia, Half-life", "url": "https://en.wikipedia.org/wiki/Half-life"}


def test_source_paths_are_looked_for_in_the_project_then_the_unit(tmp_path):
    unit = tmp_path / "project" / "teacher" / "paper" / "M1"
    shutil.copytree(FIXTURE, unit)
    (tmp_path / "project" / "refs").mkdir()
    (tmp_path / "project" / "refs" / "a b.pdf").write_bytes(b"%PDF-1.4")
    (tmp_path / "project" / "draft.md").write_text("draft", encoding="utf-8")
    (unit / "unit.toml").write_text(
        'id = "x"\npaper = "draft.md"\n'
        '[[source]]\nkey = "k1"\npath = "refs/a b.pdf"\nurl = "https://example.org/a"\n'
        '[[source]]\nkey = "k2"\ncite = "In the unit"\npath = "source/decay_law.md"\n'
        '[[source]]\nkey = "k3"\ncite = "Gone"\npath = "refs/gone.pdf"\n', encoding="utf-8")
    paper, pdf, in_unit, gone = store.sources(store.load_unit(unit))
    assert paper == {"label": "The paper: draft.md", "file": (tmp_path / "project" / "draft.md").resolve()}
    assert pdf["label"] == "k1" and pdf["file"].name == "a b.pdf" and pdf["url"] == "https://example.org/a"
    assert in_unit["file"] == (unit / "source" / "decay_law.md").resolve()
    assert gone == {"label": "Gone", "missing": "refs/gone.pdf"}

    (unit / "unit.toml").write_text('id = "x"\npaper = "draft.md (branch b), statement 1"\n', encoding="utf-8")
    assert store.sources(store.load_unit(unit)) == []   # a `paper` that is not a file is not listed
