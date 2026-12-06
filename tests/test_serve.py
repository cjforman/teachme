import asyncio
from types import SimpleNamespace


def fetch(n):
    from teachme import serve
    return asyncio.run(serve.source(SimpleNamespace(path_params={"n": n})))


def test_source_address_sends_only_the_units_source_files(unit, monkeypatch):
    monkeypatch.delenv("TEACHME_SOURCE_LINKS", raising=False)   # importing serve sets it; this puts it back after
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    (unit / "source" / "paper.pdf").write_bytes(b"%PDF-1.4")
    (unit / "source" / "page.html").write_text("<script>1</script>", encoding="utf-8")
    with open(unit / "unit.toml", "a", encoding="utf-8") as f:
        f.write('\n[[source]]\nkey = "pdf"\npath = "source/paper.pdf"\n'
                '\n[[source]]\nkey = "web page"\npath = "source/page.html"\n')

    text = fetch(1)   # the summary: a markdown file, shown as plain text
    assert text.status_code == 200 and str(text.path).endswith("decay_law.md")
    assert text.headers["content-type"].startswith("text/plain") and text.headers["content-disposition"].startswith("inline")
    pdf = fetch(3)
    assert pdf.headers["content-type"] == "application/pdf" and pdf.headers["content-disposition"].startswith("inline")
    assert fetch(4).headers["content-disposition"].startswith("attachment")   # a web page is downloaded, not run
    assert [fetch(n).status_code for n in (0, 2, 5, 99)] == [404] * 4   # no file, a web address, past the end
