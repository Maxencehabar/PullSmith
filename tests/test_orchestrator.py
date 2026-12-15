import pytest

from app.domain.models import RunFailed
from app.services import orchestrator
from app.services.orchestrator import build_task, process_card

CARD = {
    "id": "card1",
    "name": "Say bye",
    "desc": "Instructions: say bye",
    "idList": "ready",
    "labels": [],
    "attachments": [{"url": "https://trello.com/c/other"}, {"url": "https://github.com/me/app"}],
    "checklists": [{"checkItems": [{"name": "README updated"}]}],
}


class FakeTrello:
    STATUS_LABELS = frozenset({"WORKING", "SUBMITTED"})

    def __init__(self, card):
        self.card, self.log = card, []

    def get_card(self, card_id):
        return self.card

    def get_list_id(self, name):
        return {"AI Ready": "ready", "In Review": "review"}[name]

    def set_status(self, card_id, status):
        self.log.append(("status", status))

    def add_comment(self, card_id, text):
        self.log.append(("comment", text))

    def move_card(self, card_id, name):
        self.log.append(("move", name))


@pytest.fixture
def run(monkeypatch):
    def _run(job, **changes):
        board = FakeTrello({**CARD, **changes})
        monkeypatch.setattr(orchestrator, "trello", board)
        monkeypatch.setattr(orchestrator, "run_job", job)
        process_card("card1")
        return board.log

    return _run


def must_not_run(task):
    raise AssertionError("the job should not start")


def test_the_card_gives_the_task():
    task = build_task(CARD)
    assert task.repo_url == "https://github.com/me/app"
    assert task.acceptance_criteria == ["README updated"]


def test_success_moves_the_card_to_review(run):
    assert run(lambda task: "https://pr") == [
        ("status", "WORKING"),
        ("status", "SUBMITTED"),
        ("comment", "Pull request ready for review: https://pr"),
        ("move", "In Review"),
    ]


def test_a_failed_card_can_be_retried(run):
    def fail(task):
        raise RunFailed("The tests fail.")

    assert run(fail) == [("status", "WORKING"), ("status", None), ("comment", "Run failed. The tests fail.")]


def test_unexpected_errors_do_not_leak_on_the_card(run):
    def crash(task):
        raise RuntimeError("github-secret-token")

    assert "github-secret-token" not in str(run(crash))


@pytest.mark.parametrize("label", ["WORKING", "Submitted"])
def test_cards_already_taken_are_skipped(run, label):
    assert run(must_not_run, labels=[{"name": label}]) == []


def test_a_card_moved_back_is_skipped(run):
    assert run(must_not_run, idList="backlog") == []


def test_a_card_without_repo_gets_an_explanation(run):
    log = run(must_not_run, attachments=[])
    assert log[0][0] == "comment" and "github.com" in log[0][1]


def test_the_same_card_never_runs_twice_at_once(run):
    calls = []

    def job(task):
        calls.append(task.card_id)
        process_card(task.card_id)  # a second webhook arrives during the run
        return "https://pr"

    run(job)
    assert calls == ["card1"]
