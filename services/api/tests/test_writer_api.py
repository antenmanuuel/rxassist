import pytest
from fastapi.testclient import TestClient

from rxassist_api.main import create_app
from rxassist_core.config import get_settings


@pytest.mark.parametrize(
    ("company", "assistant"), [("Anthropic", "Claude"), ("OpenAI", "GPT"), ("Google", "Gemini")]
)
def test_the_page_can_say_who_receives_a_question(
    monkeypatch: pytest.MonkeyPatch, company: str, assistant: str
) -> None:
    monkeypatch.setenv(f"RXASSIST_{company.upper()}_API_KEY", "not-a-real-key")
    get_settings.cache_clear()

    response = TestClient(create_app()).get("/api/v1/writer")

    assert response.json() == {"assistant": assistant, "company": company}
    assert "not-a-real-key" not in response.text
