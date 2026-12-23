"""Konfiguracja transportu. Swiadomie nie zawiera zadnych poswiadczen —
te zyja wylacznie w `auth.Credentials`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Final

from .envfile import load as load_env_file

ENV_BASE_URL: Final[str] = "PORTFOLIO_API_URL"

DEFAULT_BASE_URL: Final[str] = "https://api.deos.work"
# Cloudflare odrzuca domyslny User-Agent httpx/curl i zwraca 403 zanim zadanie
# dojdzie do Django, dlatego wlasny UA jest wymagany, a nie kosmetyczny.
USER_AGENT: Final[str] = "portfolio-mcp/1.0"
TIMEOUT_SECONDS: Final[float] = 20.0

@dataclass(frozen=True)
class Settings:
    base_url: str = DEFAULT_BASE_URL
    user_agent: str = USER_AGENT
    timeout: float = TIMEOUT_SECONDS

    @classmethod
    def from_env(cls) -> "Settings":
        # Adres nie jest sekretem, wiec zmienna procesu moze go nadpisac —
        # wygodne przy testach przeciw lokalnemu runserverowi.
        url = (
            os.environ.get(ENV_BASE_URL)
            or load_env_file().get(ENV_BASE_URL)
            or DEFAULT_BASE_URL
        )
        return cls(base_url=url.rstrip("/"))
