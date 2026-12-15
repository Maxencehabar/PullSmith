import base64
import hashlib
import hmac
import os

# Never handed to the coding agent or to the test command of the target repo.
SECRET_ENV_PREFIXES = ("TRELLO_", "GITHUB_", "GH_", "OPENAI_")


def verify_trello_signature(secret: str, callback_url: str, body: bytes, signature: str) -> bool:
    """Trello signs each call with base64(HMAC-SHA1(api secret, body + callback URL))."""
    if not secret or not callback_url or not signature:
        return False
    digest = hmac.new(secret.encode(), body + callback_url.encode(), hashlib.sha1).digest()
    return hmac.compare_digest(base64.b64encode(digest), signature.encode())


def env_without_secrets() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(SECRET_ENV_PREFIXES)}
