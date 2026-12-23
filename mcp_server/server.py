"""Punkt wejscia serwera MCP portfolio.

Montaz warstw: poswiadczenia -> klient HTTP -> narzedzia. Token wczytujemy
raz, tutaj, i wstrzykujemy go tylko do klienta. Warstwa narzedzi go nie widzi.
"""

from __future__ import annotations

import sys

from mcp.server.mcpserver import MCPServer

from .api import PortfolioClient
from .auth import MissingCredentials, load_credentials
from .envfile import InsecureEnvFile
from .config import Settings
from .tools import register

INSTRUCTIONS = """\
Zarzadzanie projektami w portfolio deos.work.

Uwierzytelnienie jest w calosci po stronie serwera — nie ma i nie moze byc
przekazywane w argumentach narzedzi.

Projekty dziela sie na 'production' (wdrozone) i 'demo' (proof of concept).
Przed aktualizacja lub usunieciem warto potwierdzic id przez list_projects.
"""

def build_server() -> tuple[MCPServer, PortfolioClient]:
    credentials = load_credentials()
    settings = Settings.from_env()
    client = PortfolioClient(credentials, settings)

    server = MCPServer(
        name="portfolio",
        title="Portfolio deos.work",
        version="1.0.0",
        instructions=INSTRUCTIONS,
    )
    register(server, client)
    return server, client

def main() -> None:
    try:
        server, client = build_server()
    except (MissingCredentials, InsecureEnvFile) as exc:
        # Komunikat idzie na stderr; stdout jest zarezerwowany dla protokolu.
        print(f"[portfolio-mcp] {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    # Sam opis zrodla, nigdy wartosc — pomaga ustalic, ktory token jest w uzyciu.
    print(f"[portfolio-mcp] token z: {client.credentials_source}", file=sys.stderr)
    server.run(transport="stdio")

if __name__ == "__main__":
    main()
