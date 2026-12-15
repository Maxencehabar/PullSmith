from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="ignore")

    trello_key: str = ""
    trello_token: str = ""
    trello_board_id: str = ""
    # Both are needed to check that a webhook call really comes from Trello.
    trello_api_secret: str = ""
    trello_callback_url: str = ""

    github_pat: str = ""

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Command run in the cloned repo after the agent, e.g. "npm ci && npm test". Empty = no check.
    test_command: str = ""
    agent_timeout_seconds: int = 1800
    test_timeout_seconds: int = 900


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
