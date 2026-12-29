import pytest


@pytest.fixture(autouse=True)
def offline_by_default(monkeypatch):
    # Tests must never use a developer's real API credentials.
    monkeypatch.setenv('TRUSTPAY_AI_PROVIDER', 'mock')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.delenv('OPENAI_MODEL', raising=False)
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    monkeypatch.delenv('GEMINI_MODEL', raising=False)
