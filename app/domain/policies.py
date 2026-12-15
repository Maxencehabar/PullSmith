import re

MAX_BRANCH_LENGTH = 50


def sanitize_branch_name(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9._-]+", "-", raw.strip().lower())
    cleaned = re.sub(r"\.{2,}", ".", cleaned)  # git refuses ".." in a ref
    return cleaned.strip("-._") or "update"


def normalize_branch_name(name: str, suffix: str = "") -> str:
    """Return a valid feat/... or fix/... branch. A suffix is never truncated."""
    prefix, body = "feat/", name.strip()
    for known in ("feat/", "fix/"):
        if body.lower().startswith(known):
            prefix, body = known, body[len(known) :]
    tail = f"-{sanitize_branch_name(suffix)}" if suffix else ""
    room = MAX_BRANCH_LENGTH - len(prefix) - len(tail)
    body = sanitize_branch_name(sanitize_branch_name(body)[:room])
    return f"{prefix}{body}{tail}"


def find_github_repo(text: str) -> str:
    """First https://github.com/<owner>/<repo> found in the text, or an empty string."""
    match = re.search(r"https://github\.com/([\w-]+)/([\w.-]+)", text or "")
    if not match:
        return ""
    owner, name = match.group(1), match.group(2).rstrip(".")
    return f"https://github.com/{owner}/{name.removesuffix('.git')}"


def extract_instructions(description: str) -> str:
    """Text after "Instructions :", or the whole description when the marker is missing."""
    match = re.search(r"Instructions\s*:\s*(.*)", description or "", re.IGNORECASE | re.DOTALL)
    return (match.group(1) if match else description or "").strip()
