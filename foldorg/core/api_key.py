"""Keep the OpenAI API key in Windows Credential Manager, never in project or settings files."""
from __future__ import annotations

import os

import keyring
from keyring.errors import PasswordDeleteError

_SERVICE = "Foldorg"
_ACCOUNT = "openai_api_key"


def load_api_key() -> str | None:
    return keyring.get_password(_SERVICE, _ACCOUNT) or os.environ.get("OPENAI_API_KEY")


def save_api_key(value: str) -> None:
    keyring.set_password(_SERVICE, _ACCOUNT, value.strip())


def delete_api_key() -> None:
    try:
        keyring.delete_password(_SERVICE, _ACCOUNT)
    except PasswordDeleteError:
        pass
