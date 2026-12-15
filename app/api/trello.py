import json
import logging

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from app.core.config import get_settings
from app.core.security import verify_trello_signature
from app.services.orchestrator import READY_LIST, process_card

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/", status_code=202)
async def trello_webhook(
    request: Request, background: BackgroundTasks, x_trello_webhook: str = Header("")
) -> dict:
    settings = get_settings()
    body = await request.body()
    if not verify_trello_signature(
        settings.trello_api_secret, settings.trello_callback_url, body, x_trello_webhook
    ):
        raise HTTPException(status_code=401, detail="Invalid Trello signature")

    action = json.loads(body).get("action") or {}
    data = action.get("data") or {}
    card_id = (data.get("card") or {}).get("id")
    moved_to = (data.get("listAfter") or {}).get("name")
    if action.get("type") != "updateCard" or moved_to != READY_LIST or not card_id:
        return {"status": "ignored"}

    # Trello retries slow webhooks and an agent run takes minutes, so answer first.
    background.add_task(process_card, card_id)
    return {"status": "accepted"}


@router.api_route("/", methods=["GET", "HEAD"])
async def trello_webhook_verification() -> dict:
    """Trello calls this once when the webhook is created."""
    return {"status": "ok"}
