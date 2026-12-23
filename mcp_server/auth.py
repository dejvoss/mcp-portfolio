"""Poswiadczenia — jedyne miejsce w calym serwerze, ktore zna token.

Zadna warstwa wyzej (narzedzia MCP, agent) nie dostaje tokenu do reki.
`Credentials` nie wystawia go przez atrybut ani przez repr; jedyne wyjscia to
gotowy naglowek `Authorization` oraz `redact()`, ktorym zamazujemy token,
gdyby przypadkiem trafil do tresci bledu.

Token pochodzi wylacznie z klucza `PORTFOLIO_API_TOKEN` w pliku `.env`
projektu. Swiadomie nie ma innych zrodel — jedno miejsce oznacza, ze nie ma
watpliwosci, ktory token jest w uzyciu. W szczegolnosci token NIE trafia do
konfiguracji klienta MCP, ktora bywa w repo i w kopiach zapasowych.
"""

from __future__ import annotations

from typing import Final

from .envfile import env_path, load as load_env_file

ENV_TOKEN: Final[str] = "PORTFOLIO_API_TOKEN"

class MissingCredentials(RuntimeError):
    """W `.env` nie ma klucza `PORTFOLIO_API_TOKEN`."""

class Credentials:
    """Token API. Celowo nie da sie go odczytac z zewnatrz."""

    __slots__ = ("_token", "source")

    def __init__(self, token: str, source: str) -> None:
        token = token.strip()
        if not token:
            raise MissingCredentials(f"{ENV_TOKEN} w {source} jest pusty.")
        self._token = token
        # Opis zrodla, nie wartosc — bezpieczny do wypisania w diagnostyce.
        self.source = source

    def auth_headers(self) -> dict[str, str]:
        """Naglowek uwierzytelniajacy. Nie logowac zawartosci."""
        return {"Authorization": f"Token {self._token}"}

    def redact(self, text: str) -> str:
        """Zamazuje token w dowolnym tekscie (komunikaty bledow, logi)."""
        return text.replace(self._token, "<token>")

    # Zabezpieczenie przed przypadkowym wyciekiem do logow i tracebackow.
    def __repr__(self) -> str:
        return f"<Credentials source={self.source!r} token=***>"

    __str__ = __repr__

def load_credentials() -> Credentials:
    """Wczytuje token z `.env`. Wywolywane raz, przy starcie serwera."""
    path = env_path()
    token = load_env_file().get(ENV_TOKEN)
    if not token:
        raise MissingCredentials(
            f"Brak {ENV_TOKEN} w {path}. Zapisz token poleceniem:\n"
            " python -m mcp_server.set_token"
        )
    return Credentials(token, source=str(path))
