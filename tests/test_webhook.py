import base64
import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app.api import trello
from app.main import app

URL = "https://bot.test/webhooks/trello/"


def card_moved_to(name: str) -> bytes:
    data = {"card": {"id": "card1"}, "listAfter": {"name": name}}
    return json.dumps({"action": {"type": "updateCard", "data": data}}).encode()


def sign(body: bytes, secret: str = "trello-secret") -> str:
    return base64.b64encode(hmac.new(secret.encode(), body + URL.encode(), hashlib.sha1).digest()).decode()


@pytest.fixture
def started(monkeypatch):
    cards = []
    monkeypatch.setattr(trello, "process_card", cards.append)
    return cards


def post(body: bytes, signature: str | None):
    headers = {"X-Trello-Webhook": signature} if signature else {}
    return TestClient(app).post("/webhooks/trello/", content=body, headers=headers)


def test_signed_call_starts_the_card(started):
    body = card_moved_to("AI Ready")
    assert post(body, sign(body)).status_code == 202
    assert started == ["card1"]


@pytest.mark.parametrize("signature", [None, "anything", sign(card_moved_to("AI Ready"), "wrong secret")])
def test_unsigned_or_forged_calls_are_refused(started, signature):
    assert post(card_moved_to("AI Ready"), signature).status_code == 401
    assert started == []


def test_signature_covers_the_body(started):
    assert post(card_moved_to("AI Ready"), sign(card_moved_to("Done"))).status_code == 401
    assert started == []


def test_calls_are_refused_when_no_secret_is_configured(started, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("TRELLO_API_SECRET", "")
    get_settings.cache_clear()
    body = card_moved_to("AI Ready")
    assert post(body, sign(body, "")).status_code == 401


def test_other_lists_are_ignored(started):
    body = card_moved_to("Done")
    assert post(body, sign(body)).json() == {"status": "ignored"}
    assert started == []


def test_trello_can_verify_the_url():
    assert TestClient(app).head("/webhooks/trello/").status_code == 200
