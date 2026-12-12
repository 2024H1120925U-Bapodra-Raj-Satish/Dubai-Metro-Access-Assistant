from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.content import SOURCES, load, search_faq
from app.main import create_app
from app.schemas import ChatResponse


def test_mock_and_health():
    client = TestClient(create_app("mock"))
    assert client.get("/healthz").json() == {"mode": "mock", "status": "ok"}
    response = client.post("/api/chat", json={"question": "I have a suitcase and my friend uses a wheelchair"})
    assert response.status_code == 200
    data = response.json()
    assert data["answer"].startswith("Mock response")
    assert data["checklist"] == load("sample-chat.json")["checklist"]
    assert {item["url"] for item in data["citations"]} == {SOURCES[key]["url"] for key in ("access", "luggage", "contact")}
    assert client.post("/api/chat", json={"question": "   "}).status_code == 422
    ChatResponse.model_validate(load("sample-chat.json"))


def test_live_lift_uses_local_guidance():
    client = TestClient(create_app("live"))
    response = client.post("/api/chat", json={"question": "Is the lift at Union working right now?"})
    data = response.json()
    assert "800 9090" in data["answer"]
    assert "can’t verify live" in data["answer"]
    assert data["citations"][0]["url"] == SOURCES["contact"]["url"]


def test_faq():
    assert search_faq("luggage")
    assert "contact" in {item["source_id"] for item in search_faq("station lift")}
    assert search_faq("space flight") == []


def test_gemini_default_and_explicit(monkeypatch):
    gemini = Mock(return_value=ChatResponse(answer="Gemini answer"))
    monkeypatch.setattr("app.main.gemini_answer", gemini)
    client = TestClient(create_app("live"))
    assert client.post("/api/chat", json={"question": "Fares?"}).json()["answer"] == "Gemini answer"
    assert client.post("/api/chat", json={"question": "Fares?", "provider": "gemini"}).json()["answer"] == "Gemini answer"
    assert client.post("/api/chat", json={"question": "Fares?", "provider": "other"}).status_code == 422
    status = client.post("/api/chat", json={"question": "Is the Union lift working now?", "provider": "gemini"})
    assert "800 9090" in status.json()["answer"]
    assert gemini.call_count == 2
    gemini.assert_called_with("Fares?")


def test_gemini_uses_known_evidence_and_shared_checklist(monkeypatch):
    from app.gemini import GuidanceSelection, gemini_answer

    monkeypatch.setattr("app.gemini.select_guidance", lambda _: GuidanceSelection(
        source_ids=["access", "luggage", "unknown", "access"], has_luggage=True,
        needs_step_free_access=True, needs_confirmation=False,
    ))
    result = gemini_answer("Suitcase and wheelchair")
    assert [item.url for item in result.citations] == [SOURCES[key]["url"] for key in ("access", "luggage")]
    assert "do not confirm" in result.answer
    assert len(result.checklist) == 3


def test_gemini_auth_routes(monkeypatch):
    from app.gemini import create_gemini_client

    sdk = Mock()
    monkeypatch.setattr("google.genai.Client", sdk)
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    create_gemini_client()
    assert sdk.call_args.kwargs["vertexai"] is False
    assert sdk.call_args.kwargs["api_key"] == "test-only"
    retry = sdk.call_args.kwargs["http_options"].retry_options
    assert retry.attempts == 3
    assert 503 in retry.http_status_codes
    assert 401 not in retry.http_status_codes

    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "global")
    create_gemini_client()
    assert sdk.call_args.kwargs["vertexai"] is True
    assert sdk.call_args.kwargs["project"] == "test-project"
    assert "api_key" not in sdk.call_args.kwargs
