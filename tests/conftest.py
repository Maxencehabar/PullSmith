import pytest

from app.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    """Known settings for every test, whatever the machine's environment or .env contains."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("TRELLO_API_SECRET", "trello-secret")
    monkeypatch.setenv("TRELLO_CALLBACK_URL", "https://bot.test/webhooks/trello/")
    monkeypatch.setenv("TRELLO_KEY", "trello-key")
    monkeypatch.setenv("TRELLO_TOKEN", "trello-token")
    monkeypatch.setenv("TRELLO_BOARD_ID", "board")
    monkeypatch.setenv("GITHUB_PAT", "github-secret-token")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
