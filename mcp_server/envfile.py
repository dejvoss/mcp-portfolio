"""Odczyt pliku `.env`, wspolny dla `auth` (token) i `config` (adres API).

Jedno zrodlo konfiguracji: plik `.env` w katalogu projektu, obok `manage.py`.
Sciezka wyliczana jest z polozenia tego modulu, a nie z katalogu roboczego —
dzieki temu nie zalezy od tego, skad klient MCP uruchomi serwer.

Plik musi miec prawa 600. Domyslny umask daje 664, czyli plik czytelny dla
kazdego uzytkownika maszyny — a `.env` trzyma tu takze `SECRET_KEY` Django.
Za szerokie prawa zatrzymuja start; cichy fallback bylby gorszy.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Final

#: Tylko do testow: wskazuje inny plik w tym samym formacie.
ENV_FILE_OVERRIDE: Final[str] = "PORTFOLIO_MCP_ENV_FILE"

PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parent.parent

class InsecureEnvFile(RuntimeError):
    """Plik `.env` jest czytelny dla grupy albo dla innych uzytkownikow."""

def env_path() -> Path:
    override = os.environ.get(ENV_FILE_OVERRIDE)
    return Path(override).expanduser() if override else PROJECT_ROOT / ".env"

def parse(text: str) -> dict[str, str]:
    """Minimalny parser: KLUCZ=wartosc, `export` i cudzyslowy zdejmowane."""
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        key, _, value = line.partition("=")
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values

def load() -> dict[str, str]:
    """Wartosci z `.env`. Brak pliku to nie blad — zglosi go dopiero `auth`."""
    path = env_path()
    if not path.is_file():
        return {}
    mode = path.stat().st_mode
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise InsecureEnvFile(
            f"{path} jest dostepny dla grupy lub innych uzytkownikow "
            f"({oct(stat.S_IMODE(mode))}). Napraw: chmod 600 {path}"
        )
    return parse(path.read_text(encoding="utf-8"))
