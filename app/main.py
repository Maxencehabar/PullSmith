from fastapi import FastAPI

from app.api import health, trello
from app.core.logging import setup_logging

setup_logging()

app = FastAPI(title="PullSmith", version="0.2.0")

app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(trello.router, prefix="/webhooks/trello", tags=["trello"])
