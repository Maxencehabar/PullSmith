import base64
import logging
import os
import subprocess
from pathlib import Path

import httpx

from app.domain.models import RunFailed

logger = logging.getLogger(__name__)

BOT_NAME = "pullsmith-bot"
BOT_EMAIL = "pullsmith-bot@users.noreply.github.com"


def _git(*args: str, cwd: Path | None = None, token: str = "") -> str:
    """Run git. The token travels in the environment, so it is never in .git/config, argv or logs."""
    env = {
        **os.environ,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_AUTHOR_NAME": BOT_NAME,
        "GIT_AUTHOR_EMAIL": BOT_EMAIL,
        "GIT_COMMITTER_NAME": BOT_NAME,
        "GIT_COMMITTER_EMAIL": BOT_EMAIL,
    }
    if token:
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        env |= {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "http.https://github.com/.extraHeader",
            "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basic}",
        }
    # Hooks are off: the agent could have written one, and it would run with our environment.
    cmd = ["git", "-c", f"core.hooksPath={os.devnull}", *args]
    result = subprocess.run(cmd, check=False, cwd=cwd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error("git %s failed: %s", args[0], result.stderr.strip())
        raise RunFailed(f"git {args[0]} failed, see the server logs.")
    return result.stdout.strip()


def clone_repo(url: str, branch: str, target: Path, token: str) -> Path:
    logger.info("Cloning %s (branch %s)", url, branch)
    _git("clone", "--branch", branch, "--", url, str(target), token=token)
    return target


def has_changes(repo: Path) -> bool:
    return bool(_git("status", "--porcelain", cwd=repo))


def branch_exists_remote(repo: Path, branch: str, token: str) -> bool:
    return bool(_git("ls-remote", "--heads", "origin", f"refs/heads/{branch}", cwd=repo, token=token))


def commit_all(repo: Path, branch: str, message: str) -> None:
    _git("checkout", "-B", branch, cwd=repo)
    _git("add", "-A", cwd=repo)
    _git("commit", "-m", message, cwd=repo)


def push_branch(repo: Path, branch: str, token: str) -> None:
    logger.info("Pushing %s", branch)
    _git("push", "origin", branch, cwd=repo, token=token)


def create_pull_request(repo_url: str, head: str, base: str, title: str, body: str, token: str) -> str:
    slug = repo_url.removeprefix("https://github.com/")
    resp = httpx.post(
        f"https://api.github.com/repos/{slug}/pulls",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        json={"title": title, "head": head, "base": base, "body": body},
        timeout=15,
    )
    if resp.status_code >= 300:
        logger.error("GitHub refused the pull request (%s): %s", resp.status_code, resp.text)
        raise RunFailed(f"The branch {head} is pushed, but GitHub refused the pull request.")
    return resp.json()["html_url"]
