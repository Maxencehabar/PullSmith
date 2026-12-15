import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

STATUS_LABELS = {"WORKING", "SUBMITTED"}


def _call(method: str, path: str, **params: str) -> dict | list:
    settings = get_settings()
    if not (settings.trello_key and settings.trello_token):
        raise RuntimeError("TRELLO_KEY and TRELLO_TOKEN are required")
    # Credentials go in a header: in the URL they would end up in logs and error messages.
    auth = f'OAuth oauth_consumer_key="{settings.trello_key}", oauth_token="{settings.trello_token}"'
    resp = httpx.request(
        method,
        f"https://api.trello.com/1/{path}",
        params=params,
        headers={"Authorization": auth},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def get_card(card_id: str) -> dict:
    return _call(
        "GET", f"cards/{card_id}", fields="name,desc,idList,labels", attachments="true", checklists="all"
    )


def get_list_id(name: str) -> str:
    lists = _call("GET", f"boards/{get_settings().trello_board_id}/lists")
    return next((item["id"] for item in lists if item["name"] == name), "")


def move_card(card_id: str, list_name: str) -> None:
    list_id = get_list_id(list_name)
    if not list_id:
        logger.warning("No list named %s on the board", list_name)
        return
    _call("PUT", f"cards/{card_id}", idList=list_id)


def add_comment(card_id: str, text: str) -> None:
    _call("POST", f"cards/{card_id}/actions/comments", text=text)


def set_status(card_id: str, status: str | None) -> None:
    """Put one status label on the card, or none. Other labels are left alone."""
    labels = _call("GET", f"boards/{get_settings().trello_board_id}/labels", limit="1000")
    ids = {item["name"].upper(): item["id"] for item in labels if item["name"].upper() in STATUS_LABELS}
    current = _call("GET", f"cards/{card_id}", fields="idLabels")["idLabels"]
    for name, label_id in ids.items():
        if name != status and label_id in current:
            _call("DELETE", f"cards/{card_id}/idLabels/{label_id}")
    if status and status not in ids:
        logger.warning("No label named %s on the board", status)
    elif status and ids[status] not in current:
        _call("POST", f"cards/{card_id}/idLabels", value=ids[status])
