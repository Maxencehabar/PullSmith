import logging
import subprocess
from pathlib import Path

from app.core.security import env_without_secrets
from app.domain.models import RunFailed

logger = logging.getLogger(__name__)


def run_tests(repo_path: Path, command: str, timeout: int) -> bool:
    """Run the configured check. Returns False when none is set, raises when it fails."""
    if not command:
        logger.warning("TEST_COMMAND is not set: the change will not be tested")
        return False
    try:
        result = subprocess.run(
            command,
            check=False,
            cwd=repo_path,
            shell=True,
            env=env_without_secrets(),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise RunFailed(f"The tests did not finish within {timeout} seconds.") from None
    if result.returncode != 0:
        logger.error("Tests failed:\n%s\n%s", result.stdout[-4000:], result.stderr[-4000:])
        raise RunFailed("The tests fail on the agent's change, so no pull request was opened.")
    return True
