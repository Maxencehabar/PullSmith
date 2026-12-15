import logging
import subprocess
from pathlib import Path

from app.core.security import env_without_secrets
from app.domain.models import RunFailed

logger = logging.getLogger(__name__)


def run_codex(repo_path: Path, prompt: str, timeout: int) -> None:
    """Let Codex edit the clone. It gets neither the GitHub token nor the Trello keys."""
    cmd = ["codex", "exec", "-C", str(repo_path), "--sandbox", "workspace-write", prompt]
    logger.info("Running Codex in %s", repo_path)
    try:
        result = subprocess.run(
            cmd,
            check=False,
            env=env_without_secrets(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        raise RunFailed("The codex command is not installed on the server.") from None
    except subprocess.TimeoutExpired:
        raise RunFailed(f"The agent did not finish within {timeout} seconds.") from None
    logger.info("Codex output:\n%s", result.stdout[-4000:])
    if result.returncode != 0:
        logger.error("Codex failed (exit %s):\n%s", result.returncode, result.stderr[-4000:])
        raise RunFailed(f"The agent stopped with an error (exit code {result.returncode}).")
