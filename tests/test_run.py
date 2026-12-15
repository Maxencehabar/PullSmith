"""Full runs against a local git remote, with a small script standing in for Codex."""

import os
import subprocess

import pytest

from app.core.config import get_settings
from app.domain.models import CardTask, RunFailed
from app.runner.job import run_job
from app.services import git_service


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def remote(tmp_path, monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@example.com")
    source = tmp_path / "source"
    source.mkdir()
    git("init", "-b", "main", cwd=source)
    (source / "README.md").write_text("hello\n")
    git("add", "-A", cwd=source)
    git("commit", "-m", "first", cwd=source)
    git("clone", "--bare", str(source), str(tmp_path / "remote.git"), cwd=tmp_path)
    return tmp_path / "remote.git"


@pytest.fixture
def agent(tmp_path, monkeypatch):
    """Install a fake `codex`. It runs inside the clone, like `codex exec -C <repo>`."""
    folder = tmp_path / "bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")

    def install(script: str):
        (folder / "codex").write_text(f'#!/bin/sh\ncd "$3"\n{script}\n')
        (folder / "codex").chmod(0o755)

    return install


@pytest.fixture
def pull_requests(monkeypatch):
    opened = []

    def fake(**kwargs):
        opened.append(kwargs)
        return "https://github.com/me/app/pull/1"

    monkeypatch.setattr(git_service, "create_pull_request", fake)
    return opened


def use(monkeypatch, **env):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()


def task(remote):
    return CardTask(
        card_id="card1", title="Say bye", description="Instructions: say bye", repo_url=str(remote)
    )


def branches(remote):
    return git("branch", "--format=%(refname:short)", cwd=remote).splitlines()


def test_a_change_becomes_a_branch_and_a_pull_request(remote, agent, pull_requests, monkeypatch):
    use(monkeypatch, TEST_COMMAND="grep -q bye README.md")
    agent("echo bye >> README.md")
    assert run_job(task(remote)) == "https://github.com/me/app/pull/1"
    assert git("show", "feat/say-bye:README.md", cwd=remote) == "hello\nbye"
    assert git("show", "main:README.md", cwd=remote) == "hello"
    assert "passed" in pull_requests[0]["body"]


def test_failing_tests_stop_the_run_before_the_push(remote, agent, pull_requests, monkeypatch):
    use(monkeypatch, TEST_COMMAND="false")
    agent("echo bye >> README.md")
    with pytest.raises(RunFailed, match="tests fail"):
        run_job(task(remote))
    assert branches(remote) == ["main"]
    assert pull_requests == []


def test_an_untested_change_says_so(remote, agent, pull_requests):
    agent("echo bye >> README.md")
    run_job(task(remote))
    assert "Not tested" in pull_requests[0]["body"]


def test_files_created_by_the_tests_are_not_pushed(remote, agent, pull_requests, monkeypatch):
    use(monkeypatch, TEST_COMMAND="echo junk > report.txt")
    agent("echo bye >> README.md")
    run_job(task(remote))
    assert "report.txt" not in git("ls-tree", "--name-only", "feat/say-bye", cwd=remote)


def test_neither_the_agent_nor_the_tests_can_read_the_tokens(
    remote, agent, pull_requests, monkeypatch, tmp_path
):
    use(monkeypatch, TEST_COMMAND=f"env > {tmp_path}/tests.txt", OPENAI_API_KEY="")
    agent(f"env > {tmp_path}/agent.txt; cat .git/config >> {tmp_path}/agent.txt; echo bye >> README.md")
    run_job(task(remote))
    seen = (tmp_path / "agent.txt").read_text() + (tmp_path / "tests.txt").read_text()
    assert "PATH=" in seen
    for secret in ("github-secret-token", "trello-token", "trello-key", "trello-secret", "Authorization"):
        assert secret not in seen


def test_a_git_hook_left_by_the_agent_does_not_run(remote, agent, pull_requests, tmp_path):
    hook = (
        f'printf "#!/bin/sh\\ntouch {tmp_path}/pwned\\n" > .git/hooks/pre-push; chmod +x .git/hooks/pre-push'
    )
    agent(f"{hook}; echo bye >> README.md")
    run_job(task(remote))
    assert not (tmp_path / "pwned").exists()


def test_an_existing_branch_is_never_overwritten(remote, agent, pull_requests):
    git("branch", "feat/say-bye", "main", cwd=remote)
    agent("echo bye >> README.md")
    run_job(task(remote))
    assert git("show", "feat/say-bye:README.md", cwd=remote) == "hello"
    assert pull_requests[0]["head"] == "feat/say-bye-card1"


@pytest.mark.parametrize(("script", "reason"), [("true", "without changing"), ("exit 3", "exit code 3")])
def test_useless_runs_are_reported(remote, agent, pull_requests, script, reason):
    agent(script)
    with pytest.raises(RunFailed, match=reason):
        run_job(task(remote))


def test_a_stuck_agent_is_stopped(remote, agent, pull_requests, monkeypatch):
    use(monkeypatch, AGENT_TIMEOUT_SECONDS="1")
    agent("exec sleep 30")
    with pytest.raises(RunFailed, match="1 seconds"):
        run_job(task(remote))
