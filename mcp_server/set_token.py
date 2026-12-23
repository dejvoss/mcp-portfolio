"""Zapis tokenu API do pliku `.env` projektu, z prawami 600.

Token wczytujemy z wejscia standardowego, nie z argumentu polecenia — dzieki
temu nie ladzie w historii powloki ani w liscie procesow.

    python -m mcp_server.set_token

Pozostale klucze w pliku (np. SECRET_KEY Django) sa zachowane; podmieniany
jest wylacznie PORTFOLIO_API_TOKEN.
"""

from __future__ import annotations

import getpass
import os
import stat
import sys
from pathlib import Path

from .auth import ENV_TOKEN
from .envfile import env_path

def _rewrite(existing: str, token: str) -> str:
    out, replaced = [], False
    for line in existing.splitlines():
        stripped = line.strip()
        key = stripped[len("export ") :] if stripped.startswith("export ") else stripped
        if key.split("=", 1)[0].strip() == ENV_TOKEN:
            if not replaced:
                out.append(f"{ENV_TOKEN}={token}")
                replaced = True
            continue # usuwa ewentualne duplikaty
        out.append(line)
    if not replaced:
        if out and out[-1].strip():
            out.append("")
        out.append(f"{ENV_TOKEN}={token}")
    return "\n".join(out).rstrip("\n") + "\n"

def write_token(token: str, path: Path) -> None:
    token = token.strip()
    if not token:
        raise ValueError("Pusty token — nic nie zapisano.")
    if "\n" in token or "\r" in token:
        raise ValueError("Token nie moze zawierac znaku nowej linii.")
    existing = path.read_text(encoding="utf-8") if path.is_file() else ""
    content = _rewrite(existing, token)
    # Tworzymy od razu z prawami 600, zeby nie bylo momentu, w ktorym plik
    # jest szerzej czytelny. Istniejacemu plikowi tez domykamy prawa.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)
    os.chmod(path, 0o600)

def main() -> None:
    path = env_path()
    token = (
        getpass.getpass("Token API portfolio (nie bedzie widoczny): ")
        if sys.stdin.isatty()
        else sys.stdin.read()
    )
    try:
        write_token(token, path)
    except ValueError as exc:
        print(f"[portfolio-mcp] {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    print(f"Zapisano {ENV_TOKEN} w {path} (prawa {oct(stat.S_IMODE(path.stat().st_mode))}).")

if __name__ == "__main__":
    main()
