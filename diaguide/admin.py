"""Admin authentication (RG 34-35) and runtime settings.

python -m diaguide.admin hash     -> prompts for a password, prints the bcrypt hash to put in .env (ADMIN_PASSWORD_HASH)
"""
import getpass
import json
import secrets
import time

import bcrypt

from . import config

SESSION_SECONDS = 3600
_tokens: dict[str, float] = {}
SETTINGS_PATH = config.INDEX_DIR / "settings.json"


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def login(pw: str) -> str | None:
    h = config.ADMIN_PASSWORD_HASH
    if not h or not bcrypt.checkpw(pw.encode(), h.encode()):
        return None
    tok = secrets.token_urlsafe(32)
    _tokens[tok] = time.time() + SESSION_SECONDS
    return tok


def check(token: str | None) -> bool:
    exp = _tokens.get(token or "")
    return bool(exp and exp > time.time())


def logout(token: str):
    _tokens.pop(token, None)


def apply_settings():
    """Admin choices (LLM / embedding model) survive restarts in index/settings.json."""
    if SETTINGS_PATH.exists():
        s = json.loads(SETTINGS_PATH.read_text())
        config.LLM_MODEL = s.get("llm_model", config.LLM_MODEL)
        config.EMBED_MODEL = s.get("embed_model", config.EMBED_MODEL)


def save_settings(**kw):
    s = json.loads(SETTINGS_PATH.read_text()) if SETTINGS_PATH.exists() else {}
    s.update(kw)
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    staged = SETTINGS_PATH.with_suffix(".tmp")
    staged.write_text(json.dumps(s))
    staged.replace(SETTINGS_PATH)
    apply_settings()


if __name__ == "__main__":
    pw = getpass.getpass("Admin password: ")
    if len(pw) < 10 or len(pw.encode()) > 72:
        raise SystemExit("Use at least 10 characters and at most 72 UTF-8 bytes.")
    print(hash_password(pw))
