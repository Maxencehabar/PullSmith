import subprocess

import pytest

from app.domain.policies import extract_instructions, find_github_repo, normalize_branch_name


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("feat/add-login", "feat/add-login"),
        ("Fix/Crash On Start!", "fix/crash-on-start"),
        ("add dark mode", "feat/add-dark-mode"),
        ("Corrige l'écran d'accueil", "feat/corrige-l-cran-d-accueil"),
        ("feat/../../etc", "feat/etc"),
        ("", "feat/update"),
    ],
)
def test_branch_names(raw, expected):
    assert normalize_branch_name(raw) == expected


@pytest.mark.parametrize("raw", ["a" * 200, "x" * 44 + "-" * 30, "a..b", "é" * 80, "--option"])
def test_git_accepts_every_branch_name(raw):
    name = normalize_branch_name(raw)
    assert len(name) <= 50
    assert subprocess.run(["git", "check-ref-format", "--branch", name], check=False).returncode == 0


def test_suffix_survives_truncation():
    assert normalize_branch_name("feat/" + "a" * 200, suffix="693c2f1f").endswith("-693c2f1f")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("see https://github.com/me/app.", "https://github.com/me/app"),
        ("https://github.com/me/app.git", "https://github.com/me/app"),
        ("https://github.com/me/app/issues/4", "https://github.com/me/app"),
        ("https://evil.test/github.com/me/app", ""),
        ("https://github.com.evil.test/me/app", ""),
        ("", ""),
    ],
)
def test_only_github_repos_are_accepted(text, expected):
    assert find_github_repo(text) == expected


def test_instructions_marker():
    assert extract_instructions("Repo: x\nInstructions :\nAdd a button\nin red") == "Add a button\nin red"
    assert extract_instructions("Add a button") == "Add a button"
