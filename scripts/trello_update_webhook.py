"""Register TRELLO_CALLBACK_URL for the board, and drop this app's previous webhooks on it."""

import httpx

from app.core.config import get_settings

API = "https://api.trello.com/1"
PATH = "/webhooks/trello/"


def main() -> None:
    settings = get_settings()
    if not all([settings.trello_key, settings.trello_token, settings.trello_board_id]):
        raise SystemExit("Set TRELLO_KEY, TRELLO_TOKEN and TRELLO_BOARD_ID first.")
    if not settings.trello_callback_url.endswith(PATH):
        raise SystemExit(f"TRELLO_CALLBACK_URL must end with {PATH}")

    auth = f'OAuth oauth_consumer_key="{settings.trello_key}", oauth_token="{settings.trello_token}"'
    with httpx.Client(headers={"Authorization": auth}, timeout=15) as client:
        existing = client.get(f"{API}/tokens/{settings.trello_token}/webhooks").raise_for_status().json()
        for hook in existing:
            # The token may serve other apps: only touch ours, on this board.
            if hook["idModel"] == settings.trello_board_id and hook["callbackURL"].endswith(PATH):
                client.delete(f"{API}/webhooks/{hook['id']}").raise_for_status()
                print(f"Deleted {hook['callbackURL']}")
        client.post(
            f"{API}/webhooks",
            json={"callbackURL": settings.trello_callback_url, "idModel": settings.trello_board_id},
        ).raise_for_status()
    print(f"Registered {settings.trello_callback_url}")


if __name__ == "__main__":
    main()
