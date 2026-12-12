from app import retrieval
from app.gemini import GuidanceSelection, gemini_answer


def test_index_refresh_and_page_citation(tmp_path, monkeypatch):
    monkeypatch.setattr(retrieval, "DB", tmp_path / "test.sqlite")
    monkeypatch.setattr(retrieval, "DOCUMENTS", {"access": ("Guide", "metro")})
    calls = []

    def fetch(doc):
        calls.append(doc)
        if len(calls) > 1:
            raise TimeoutError()
        return [(doc, 23, "Metro tactile guidance paths")]

    monkeypatch.setattr(retrieval, "download", fetch)
    retrieval.refresh()
    retrieval.refresh()
    assert calls == ["access"]
    retrieval.refresh(force=True)
    assert len(calls) == 2
    sources = retrieval.retrieve("tactile paths")
    key = next(k for k in sources if k.startswith("r"))
    selection = GuidanceSelection(answer="Tactile paths are provided.", source_ids=[key],
        has_luggage=False, needs_step_free_access=False, needs_confirmation=False)
    selection._sources = sources
    monkeypatch.setattr("app.gemini.select_guidance", lambda _: selection)
    result = gemini_answer("tactile paths")
    assert result.citations[0].url.endswith("#page=23")
    assert result.answer == selection.answer
    selection.source_ids = ["invented"]
    assert selection.answer not in gemini_answer("tactile paths").answer


def test_html_sections():
    html = b"<nav>Ignore</nav><h2>Tickets</h2><p>Tap in</p><h2>Exit</h2><p>Tap out</p>"
    assert list(retrieval.extract(html, False)) == [(0,"Tickets | Tap in"), (0,"Exit | Tap out")]


def test_general_lift_question():
    from app.guidance import lift_status
    assert lift_status("Are lifts available at every Metro station?") is None
    assert lift_status("Are lifts available at every station today?") is not None
