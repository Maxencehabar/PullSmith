import json
import logging

from openai import OpenAI

from app.core.config import get_settings
from app.domain.policies import normalize_branch_name

logger = logging.getLogger(__name__)

PROMPT = (
    "You name git branches and commits. From the task, return JSON with two keys. "
    "branch: starts with feat/ or fix/, kebab-case, ASCII, at most 50 characters. "
    "commit: one line, at most 72 characters."
)


def propose_branch_and_commit(instructions: str) -> tuple[str, str]:
    """Ask a small model for names. A naming problem never stops a run, hence the fallback."""
    first_line = (instructions.strip().splitlines() or ["update"])[0]
    branch, commit = normalize_branch_name(first_line), "chore: apply agent changes"
    settings = get_settings()
    if not settings.openai_api_key:
        return branch, commit
    try:
        resp = OpenAI(api_key=settings.openai_api_key).chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": instructions}],
            response_format={"type": "json_object"},
        )
        parsed = json.loads(resp.choices[0].message.content or "{}")
        return str(parsed.get("branch") or branch), str(parsed.get("commit") or commit).splitlines()[0]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not get a branch name from the model: %s", exc)
        return branch, commit
