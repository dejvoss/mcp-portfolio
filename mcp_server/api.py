"""Klient HTTP API portfolio.

Jedyna warstwa, ktora dotyka `Credentials`. Wystawia w gore metody domenowe
(`list_projects`, `create_project`, ...), a nie generyczne "wyslij zadanie" —
dzieki temu warstwa narzedzi nie moze zbudowac dowolnego zapytania ani podmienic
adresu, a token nigdy nie przechodzi przez jej argumenty.
"""

from __future__ import annotations

from typing import Any, Final

import httpx

from .auth import Credentials
from .config import Settings

PROJECTS_PATH: Final[str] = "/api/portfolio/projects/"

PROJECT_TYPES: Final[frozenset[str]] = frozenset({"production", "demo"})
CATEGORIES: Final[frozenset[str]] = frozenset({"tech", "data", "web"})
# Branza klienta. Puste ("") tez jest poprawne i znaczy "nie dotyczy".
INDUSTRIES: Final[frozenset[str]] = frozenset({
    "gastronomia", "beauty", "budownictwo", "uslugi", "motoryzacja", "handel",
    "nieruchomosci", "edukacja", "rzemioslo", "sport", "zwierzeta", "it",
})
MEDIA_TYPES: Final[frozenset[str]] = frozenset({"video", "image"})
MAX_PAGE_SIZE: Final[int] = 50

class ApiError(RuntimeError):
    """Blad zwrocony przez API albo blad transportu, juz po sanityzacji."""

class PortfolioClient:
    def __init__(self, credentials: Credentials, settings: Settings) -> None:
        self._credentials = credentials
        self._settings = settings
        self._http: httpx.AsyncClient | None = None

    @property
    def credentials_source(self) -> str:
        """Opis zrodla tokenu do diagnostyki. Nigdy sama wartosc."""
        return self._credentials.source

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(
                base_url=self._settings.base_url,
                timeout=self._settings.timeout,
                headers={
                    "User-Agent": self._settings.user_agent,
                    "Accept": "application/json",
                },
                follow_redirects=False,
            )
        return self._http

    async def aclose(self) -> None:
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        authenticated: bool,
    ) -> Any:
        client = await self._client()
        # Naglowek uwierzytelniajacy powstaje tutaj i nigdzie indziej.
        headers = self._credentials.auth_headers() if authenticated else {}
        try:
            response = await client.request(
                method, path, params=params, json=json, headers=headers
            )
        except httpx.HTTPError as exc:
            raise ApiError(self._sanitize(f"Blad polaczenia z API: {exc}")) from None

        if response.status_code == 204:
            return None
        if response.is_success:
            try:
                return response.json()
            except ValueError:
                raise ApiError("API zwrocilo odpowiedz, ktora nie jest JSON-em.") from None

        raise ApiError(self._sanitize(self._describe_failure(response)))

    def _describe_failure(self, response: httpx.Response) -> str:
        code = response.status_code
        if code == 401:
            return (
                "401 — API odrzucilo uwierzytelnienie. Token jest nieprawidlowy "
                "albo wygasl; wymien go w konfiguracji serwera MCP."
            )
        if code == 403:
            body = response.text[:200].lower()
            if "cloudflare" in body or "cf-ray" in response.headers:
                return (
                    "403 od Cloudflare — zadanie nie doszlo do aplikacji. "
                    "Najczestsza przyczyna to brak wlasnego naglowka User-Agent."
                )
            return "403 — konto nie ma uprawnien do tej operacji."
        if code == 404:
            return "404 — nie ma projektu o takim id."
        if code == 429:
            return "429 — przekroczony limit zadan. Sprobuj za jakis czas."
        try:
            return f"{code} — {response.json()}"
        except ValueError:
            return f"{code} — {response.text[:300]}"

    def _sanitize(self, text: str) -> str:
        """Ostatnia linia obrony: token nie moze wyjsc w tresci bledu."""
        return self._credentials.redact(text)

    # --- operacje domenowe -------------------------------------------------

    async def list_projects(
        self,
        *,
        project_type: str | None = None,
        industry: str | None = None,
        category: str | None = None,
        tag: str | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> Any:
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if project_type is not None:
            params["project_type"] = project_type
        if industry is not None:
            params["industry"] = industry
        if category is not None:
            params["category"] = category
        if tag is not None:
            params["tag"] = tag
        # Odczyt jest publiczny, ale uwierzytelniamy sie i tak — spojnie
        # i bez rozgalezien w warstwie wyzej.
        return await self._request("GET", PROJECTS_PATH, params=params, authenticated=True)

    async def get_project(self, project_id: int) -> Any:
        return await self._request(
            "GET", f"{PROJECTS_PATH}{project_id}/", authenticated=True
        )

    async def create_project(self, payload: dict[str, Any]) -> Any:
        return await self._request(
            "POST", PROJECTS_PATH, json=payload, authenticated=True
        )

    async def update_project(self, project_id: int, payload: dict[str, Any]) -> Any:
        return await self._request(
            "PATCH", f"{PROJECTS_PATH}{project_id}/", json=payload, authenticated=True
        )

    async def delete_project(self, project_id: int) -> None:
        await self._request(
            "DELETE", f"{PROJECTS_PATH}{project_id}/", authenticated=True
        )
