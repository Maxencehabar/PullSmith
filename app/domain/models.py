from pydantic import BaseModel, Field


class CardTask(BaseModel):
    card_id: str
    title: str
    description: str
    repo_url: str
    base_branch: str = "main"
    acceptance_criteria: list[str] = Field(default_factory=list)


class RunFailed(Exception):
    """The run stopped for a reason that is safe to post on the Trello card."""
