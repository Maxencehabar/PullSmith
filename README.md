# PullSmith

Move a Trello card to a list, get a pull request written by a coding agent.

It runs [Codex CLI](https://github.com/openai/codex) and never merges anything: a person reviews the pull request.

## What happens when a card moves to "AI Ready"

1. Trello calls the server. The call is refused if its signature is wrong.
2. The bot reads the card: the GitHub link, the instructions and the checklist.
3. It clones the repo into a temporary folder and runs Codex there.
4. It commits the change, then runs your test command. If the tests fail, nothing is pushed.
5. It pushes a `feat/` or `fix/` branch and opens the pull request.
6. The card moves to "In Review" with a link. If something went wrong, the card gets a comment with the reason and can be retried.

## What changed in 0.2

The first version (December 2025) ran on my laptop and had real problems:

- **The agent could read my GitHub token.** When the token was set in the environment, the agent inherited it, and the clone kept a copy in `.git/config`. The bot now passes it only to its own git commands.
- **Anyone with the URL could start a run.** The webhook only checked that a signature header was present. It now checks the signature against the body.
- **Tests were never run.** The function existed and logged "skipping".
- **A failed card was stuck.** It kept its `WORKING` label, so the bot skipped it forever.
- **The whole run happened inside the webhook call.** Trello expects a quick answer, and an agent needs minutes.

All of these are fixed, and the tests cover the first four. They run the whole flow against a local git remote, with a small script in place of Codex.

## Limits

- **Anyone who can edit the board can tell the agent what to do.** Keep the board private and limit the GitHub token to the repos the bot may change.
- **The temporary folder is not a sandbox.** Codex limits what the agent can write, but your test command runs code the agent may have changed. Use a machine or container that holds nothing else, including no readable `.env`.
- **Passing tests do not mean the change is right.** If the agent edits the tests themselves, PullSmith does not notice.
- **Runs live in memory.** If the server stops during a run, remove the `WORKING` label by hand and move the card again.
- The base branch is always `main`, and only GitHub is supported.

## Run it

You need Python 3.11+, git, and Codex CLI installed and logged in.

```bash
git clone https://github.com/Maxencehabar/PullSmith && cd PullSmith
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env    # then fill it in
uvicorn app.main:app --port 8000
```

On the Trello board, create the lists `AI Ready` and `In Review`, and the labels `WORKING` and `SUBMITTED`. Trello needs a public HTTPS address, so use a tunnel such as `ngrok http 8000` when you run it locally. Set that address in `TRELLO_CALLBACK_URL`, then register it while the server is running:

```bash
python -m scripts.trello_update_webhook
```

A card needs a `https://github.com/owner/repo` link, as an attachment or in the description. If the description contains `Instructions :`, only the text after it goes to the agent. Checklist items are added as acceptance criteria.

## Tests

```bash
ruff check . && pytest
```
