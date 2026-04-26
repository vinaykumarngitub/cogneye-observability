from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Iterable
import hmac
import os


@dataclass(frozen=True)
class AuthConfig:
    require_auth: bool
    key_hashes: tuple[str, ...]

    @classmethod
    def from_env(cls) -> "AuthConfig":
        require_auth = os.getenv("COGNEYE_REQUIRE_AUTH", "true").lower() not in {"0", "false", "no"}
        keys = [key.strip() for key in os.getenv("COGNEYE_API_KEYS", "dev-key").split(",") if key.strip()]
        return cls.from_keys(keys, require_auth=require_auth)

    @classmethod
    def from_keys(cls, keys: Iterable[str], require_auth: bool = True) -> "AuthConfig":
        return cls(require_auth=require_auth, key_hashes=tuple(hash_key(key) for key in keys))

    def verify(self, provided: str | None) -> bool:
        if not self.require_auth:
            return True
        if not provided:
            return False
        provided_hash = hash_key(provided)
        return any(hmac.compare_digest(provided_hash, allowed) for allowed in self.key_hashes)


def hash_key(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def parse_auth_header(headers: dict[str, str]) -> str | None:
    auth = headers.get("Authorization") or headers.get("authorization")
    if auth and auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    return headers.get("X-Cogneye-Api-Key") or headers.get("x-cogneye-api-key")

