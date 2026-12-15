import logging
from threading import Lock

from app.domain.models import CardTask, RunFailed
from app.domain.policies import find_github_repo
from app.runner.job import run_job
from app.services import trello_service as trello

logger = logging.getLogger(__name__)

READY_LIST = "AI Ready"
REVIEW_LIST = "In Review"

_running: set[str] = set()
_lock = Lock()


def build_task(card: dict) -> CardTask | None:
    """Turn a Trello card into a task, or None when no GitHub repo is linked."""
    links = [item.get("url") or "" for item in card.get("attachments") or []]
    repo_url = next(filter(None, map(find_github_repo, [*links, card.get("desc") or ""])), "")
    if not repo_url:
        return None
    items = [item for lst in card.get("checklists") or [] for item in lst.get("checkItems") or []]
    return CardTask(
        card_id=card["id"],
        title=card.get("name") or "",
        description=card.get("desc") or "",
        repo_url=repo_url,
        acceptance_criteria=[item["name"] for item in items if item.get("name")],
    )


def process_card(card_id: str) -> None:
    """Run one card from start to finish. The same card never runs twice at once."""
    with _lock:
        if card_id in _running:
            logger.info("Card %s is already running", card_id)
            return
        _running.add(card_id)
    try:
        _process(card_id)
    except Exception:
        logger.exception("Card %s: unexpected error", card_id)
    finally:
        with _lock:
            _running.discard(card_id)


def _process(card_id: str) -> None:
    card = trello.get_card(card_id)
    labels = {(label.get("name") or "").upper() for label in card.get("labels") or []}
    if labels & trello.STATUS_LABELS:
        logger.info("Card %s already has a status label, skipping", card_id)
        return
    if card.get("idList") != trello.get_list_id(READY_LIST):
        logger.info("Card %s has left the %s list, skipping", card_id, READY_LIST)
        return
    task = build_task(card)
    if task is None:
        trello.add_comment(card_id, "I need a https://github.com/owner/repo link on this card.")
        return

    trello.set_status(card_id, "WORKING")
    try:
        pr_url = run_job(task)
    except Exception as exc:
        logger.exception("Card %s failed", card_id)
        reason = str(exc) if isinstance(exc, RunFailed) else "Unexpected error, see the server logs."
        # Without this the card would keep its WORKING label and could never be retried.
        trello.set_status(card_id, None)
        trello.add_comment(card_id, f"Run failed. {reason}")
        return
    trello.set_status(card_id, "SUBMITTED")
    trello.add_comment(card_id, f"Pull request ready for review: {pr_url}")
    trello.move_card(card_id, REVIEW_LIST)
