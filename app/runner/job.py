import logging

from app.core.config import get_settings
from app.domain.models import CardTask, RunFailed
from app.domain.policies import extract_instructions, normalize_branch_name
from app.runner.sandbox import temp_workspace
from app.runner.verifier import run_tests
from app.services import git_service as git
from app.services.codex_agent import run_codex
from app.services.llm import propose_branch_and_commit

logger = logging.getLogger(__name__)


def build_prompt(task: CardTask) -> str:
    instructions = extract_instructions(task.description) or task.title
    if not task.acceptance_criteria:
        return instructions
    criteria = "\n".join(f"- {item}" for item in task.acceptance_criteria)
    return f"{instructions}\n\nAcceptance criteria:\n{criteria}"


def run_job(task: CardTask) -> str:
    """Clone, run the agent, test, push, open the pull request. Returns its URL."""
    settings = get_settings()
    if not settings.github_pat:
        raise RunFailed("GITHUB_PAT is not set, so the bot cannot push.")
    prompt = build_prompt(task)

    with temp_workspace() as workspace:
        repo = git.clone_repo(task.repo_url, task.base_branch, workspace / "repo", settings.github_pat)
        run_codex(repo, prompt, settings.agent_timeout_seconds)
        if not git.has_changes(repo):
            raise RunFailed("The agent finished without changing any file.")
        suggestion, message = propose_branch_and_commit(prompt)
        branch = normalize_branch_name(suggestion)
        if git.branch_exists_remote(repo, branch, settings.github_pat):
            branch = normalize_branch_name(suggestion, suffix=task.card_id)
        # Commit before testing, so files created by the tests never end up in the pull request.
        git.commit_all(repo, branch, message)
        tested = run_tests(repo, settings.test_command, settings.test_timeout_seconds)
        git.push_branch(repo, branch, settings.github_pat)

    note = f"`{settings.test_command}` passed." if tested else "Not tested: no TEST_COMMAND is set."
    return git.create_pull_request(
        repo_url=task.repo_url,
        head=branch,
        base=task.base_branch,
        title=task.title or message,
        body=f"{prompt}\n\n---\nWritten by a coding agent. {note} Please review before merging.",
        token=settings.github_pat,
    )
