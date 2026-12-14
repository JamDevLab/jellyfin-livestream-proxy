# SPDX-License-Identifier: AGPL-3.0-or-later
"""Settings from environment variables.

Every setting has a default, so the program starts with no variables at all.
Secrets can also come from a file (``NAME_FILE``), which suits Docker secrets.
The names of version 0.x (``CLIENT_ID``, ``CLIENT_SECRET``) are still read.
"""

from __future__ import annotations

import os
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


class ConfigError(ValueError):
    """A setting has a value the program cannot use."""


@dataclass(frozen=True)
class Config:
    data_dir: Path = Path("data")
    bind: str = "0.0.0.0"
    port: int = 5000
    base_url: str = ""
    twitch_client_id: str = ""
    twitch_client_secret: str = ""
    jellyfin_url: str = ""
    jellyfin_api_key: str = ""
    web_password: str = ""
    access_token: str = ""
    poll_interval: int = 120
    quality: str = "best"
    streamlink_args: tuple[str, ...] = field(default_factory=tuple)
    status_in_name: bool = True
    refresh_channel: bool = False
    picture: str = "preview"
    schedule: bool = True
    verbose: bool = False

    @property
    def twitch_enabled(self) -> bool:
        return bool(self.twitch_client_id and self.twitch_client_secret)

    @property
    def jellyfin_enabled(self) -> bool:
        return bool(self.jellyfin_url and self.jellyfin_api_key)

    @property
    def channels_file(self) -> Path:
        return self.data_dir / "channels.txt"


PICTURES = ("preview", "category", "logo", "none")
_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off", ""}


def _get(env: Mapping[str, str], *names: str) -> str:
    """Return the first variable that is set, or read it from ``NAME_FILE``."""
    for name in names:
        value = env.get(name)
        if value is not None and value.strip():
            return value.strip()
        path = env.get(name + "_FILE")
        if path:
            try:
                return Path(path).read_text(encoding="utf-8").strip()
            except OSError as exc:
                raise ConfigError(f"{name}_FILE: cannot read {path}: {exc}") from exc
    return ""


def _bool(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = env.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    raise ConfigError(f"{name}: expected 1 or 0, got {raw!r}")


def _int(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name}: expected a number, got {raw!r}") from None
    if not low <= value <= high:
        raise ConfigError(f"{name}: must be between {low} and {high}, got {value}")
    return value


def load(env: Mapping[str, str] | None = None) -> Config:
    env = os.environ if env is None else env
    base_url = _get(env, "JLP_BASE_URL").rstrip("/")
    if base_url and not base_url.startswith(("http://", "https://")):
        raise ConfigError(f"JLP_BASE_URL: must start with http:// or https://, got {base_url!r}")
    jellyfin_url = _get(env, "JELLYFIN_URL").rstrip("/")
    if jellyfin_url and not jellyfin_url.startswith(("http://", "https://")):
        raise ConfigError(f"JELLYFIN_URL: must start with http:// or https://, got {jellyfin_url!r}")
    try:
        extra = tuple(shlex.split(_get(env, "JLP_STREAMLINK_ARGS")))
    except ValueError as exc:
        raise ConfigError(f"JLP_STREAMLINK_ARGS: {exc}") from None
    password = _get(env, "JLP_WEB_PASSWORD")
    if password and len(password) < 8:
        raise ConfigError("JLP_WEB_PASSWORD: use at least 8 characters")
    token = _get(env, "JLP_ACCESS_TOKEN")
    if token and (len(token) < 16 or not all((c.isascii() and c.isalnum()) or c in "-_" for c in token)):
        raise ConfigError("JLP_ACCESS_TOKEN: use at least 16 letters, digits, - or _")
    quality = _get(env, "JLP_QUALITY") or "best"
    if not all(c.isalnum() or c in ",_+-" for c in quality):
        raise ConfigError(f"JLP_QUALITY: unexpected characters in {quality!r}")
    picture = _get(env, "JLP_PICTURE").lower() or "preview"
    if picture not in PICTURES:
        raise ConfigError(f"JLP_PICTURE: expected one of {', '.join(PICTURES)}, got {picture!r}")
    return Config(
        data_dir=Path(_get(env, "JLP_DATA") or "data"),
        bind=_get(env, "JLP_BIND") or "0.0.0.0",
        port=_int(env, "JLP_PORT", 5000, 1, 65535),
        base_url=base_url,
        twitch_client_id=_get(env, "TWITCH_CLIENT_ID", "CLIENT_ID"),
        twitch_client_secret=_get(env, "TWITCH_CLIENT_SECRET", "CLIENT_SECRET"),
        jellyfin_url=jellyfin_url,
        jellyfin_api_key=_get(env, "JELLYFIN_API_KEY"),
        web_password=password,
        access_token=token,
        poll_interval=_int(env, "JLP_POLL_INTERVAL", 120, 30, 3600),
        quality=quality,
        streamlink_args=extra,
        status_in_name=_bool(env, "JLP_STATUS_IN_NAME", True),
        refresh_channel=_bool(env, "JLP_REFRESH_CHANNEL", False),
        picture=picture,
        schedule=_bool(env, "JLP_SCHEDULE", True),
        verbose=_bool(env, "JLP_VERBOSE", False),
    )
