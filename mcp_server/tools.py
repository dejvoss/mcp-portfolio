"""Narzedzia MCP — czysta logika domenowa.

Ten modul nie importuje `auth` i nie widzi tokenu. Dostaje gotowego klienta
i wola na nim metody domenowe. Zaden argument narzedzia nie przyjmuje
poswiadczen ani adresu URL, wiec agent nie ma czym manipulowac: nie podmieni
hosta, nie wstrzyknie naglowka i nie odczyta tokenu.
"""

from __future__ import annotations

import functools
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .api import (
    CATEGORIES,
    INDUSTRIES,
    MAX_PAGE_SIZE,
    MEDIA_TYPES,
    PROJECT_TYPES,
    ApiError,
    PortfolioClient,
)

class InvalidArgument(ToolError):
    """Argument odrzucony lokalnie, zanim poszedl do API.

    Dziedziczy po `ToolError`, bo SDK przepuszcza do modelu tresc wylacznie
    tego wyjatku — kazdy inny zamienia na bezuzyteczne "Error executing tool".
    """

_R = TypeVar("_R")

def _expected_failures(
    fn: Callable[..., Awaitable[_R]],
) -> Callable[..., Awaitable[_R]]:
    """Zamienia bledy API na `ToolError`, zeby komunikat dotarl do modelu.

    Dzieki temu `api.py` pozostaje zwyklym klientem HTTP, bez zaleznosci od MCP,
    a mimo to jego zsanityzowane komunikaty (bez tokenu) trafiaja do agenta.
    """

    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> _R:
        try:
            return await fn(*args, **kwargs)
        except ApiError as exc:
            raise ToolError(str(exc)) from None

    return wrapper

def _check_choice(name: str, value: str | None, allowed: frozenset[str]) -> None:
    if value is not None and value not in allowed:
        raise InvalidArgument(
            f"{name}={value!r} jest niedozwolone. Dopuszczalne: {sorted(allowed)}."
        )

def _check_id(project_id: int) -> int:
    if not isinstance(project_id, int) or isinstance(project_id, bool) or project_id < 1:
        raise InvalidArgument("project_id musi byc dodatnia liczba calkowita.")
    return project_id

def _build_payload(
    *,
    title: str | None = None,
    title_pl: str | None = None,
    short_description: str | None = None,
    short_description_pl: str | None = None,
    media_url: str | None = None,
    media_type: str | None = None,
    category: str | None = None,
    project_type: str | None = None,
    industry: str | None = None,
    demo_url: str | None = None,
    github_repo: str | None = None,
    case_study_post: str | None = None,
    created_at: str | None = None,
    tag_names: list[str] | None = None,
) -> dict[str, Any]:
    _check_choice("project_type", project_type, PROJECT_TYPES)
    _check_choice("category", category, CATEGORIES)
    _check_choice("media_type", media_type, MEDIA_TYPES)
    # "" jest poprawne — tak kasuje sie branze; reszta musi byc ze slownika.
    if industry:
        _check_choice("industry", industry, INDUSTRIES)

    candidates = {
        "title": title,
        "title_pl": title_pl,
        "short_description": short_description,
        "short_description_pl": short_description_pl,
        "media_url": media_url,
        "media_type": media_type,
        "category": category,
        "project_type": project_type,
        "industry": industry,
        "demo_url": demo_url,
        "github_repo": github_repo,
        "case_study_post": case_study_post,
        "created_at": created_at,
        "tag_names": tag_names,
    }
    # Pomijamy pola nieustawione, zeby PATCH nie kasowal wartosci, ktorych
    # wywolujacy w ogole nie dotknal.
    return {key: value for key, value in candidates.items() if value is not None}

def register(server: MCPServer, client: PortfolioClient) -> None:
    """Rejestruje narzedzia. Klient wstrzykiwany, nie tworzony tutaj."""

    @server.tool(
        description=(
            "Lista projektow w portfolio. Filtry opcjonalne: industry (branza), project_type "
            "('production' albo 'demo'), category ('tech', 'data', 'web'), tag "
            "(nazwa taga). Wynik jest stronicowany."
        ),
        annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True),
    )
    @_expected_failures
    async def list_projects(
        project_type: str | None = None,
        industry: str | None = None,
        category: str | None = None,
        tag: str | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> dict[str, Any]:
        _check_choice("project_type", project_type, PROJECT_TYPES)
        _check_choice("industry", industry, INDUSTRIES)
        _check_choice("category", category, CATEGORIES)
        if page < 1:
            raise InvalidArgument("page musi byc >= 1.")
        if not 1 <= page_size <= MAX_PAGE_SIZE:
            raise InvalidArgument(f"page_size musi miescic sie w 1..{MAX_PAGE_SIZE}.")
        return await client.list_projects(
            project_type=project_type,
            industry=industry,
            category=category,
            tag=tag,
            page=page,
            page_size=page_size,
        )

    @server.tool(
        description="Zwraca pojedynczy projekt po jego id.",
        annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True),
    )
    @_expected_failures
    async def get_project(project_id: int) -> dict[str, Any]:
        return await client.get_project(_check_id(project_id))

    @server.tool(
        description=(
            "Tworzy nowy projekt. Wymagane: title, short_description, media_url. "
            "created_at jest opcjonalne — bez niego ustawia sie biezacy czas. "
            "tag_names to lista nazw tagow; nieistniejace tagi powstana same. "
            "industry to branza klienta (filtr na froncie), jedna z: gastronomia, "
            "beauty, budownictwo, uslugi, motoryzacja, handel, nieruchomosci, "
            "edukacja, rzemioslo, sport, zwierzeta, it — pomin tam, gdzie branza "
            "nie ma zastosowania."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False),
    )
    @_expected_failures
    async def create_project(
        title: str,
        short_description: str,
        media_url: str,
        project_type: str = "production",
        category: str = "tech",
        media_type: str = "video",
        industry: str | None = None,
        title_pl: str | None = None,
        short_description_pl: str | None = None,
        demo_url: str | None = None,
        github_repo: str | None = None,
        case_study_post: str | None = None,
        created_at: str | None = None,
        tag_names: list[str] | None = None,
    ) -> dict[str, Any]:
        payload = _build_payload(
            title=title,
            short_description=short_description,
            media_url=media_url,
            project_type=project_type,
            industry=industry,
            category=category,
            media_type=media_type,
            title_pl=title_pl,
            short_description_pl=short_description_pl,
            demo_url=demo_url,
            github_repo=github_repo,
            case_study_post=case_study_post,
            created_at=created_at,
            tag_names=tag_names,
        )
        return await client.create_project(payload)

    @server.tool(
        description=(
            "Aktualizuje istniejacy projekt. Zmienia wylacznie przekazane pola; "
            "pominiete zostaja nietkniete. Podanie tag_names zastepuje caly "
            "zestaw tagow. industry='' kasuje branze."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False),
    )
    @_expected_failures
    async def update_project(
        project_id: int,
        title: str | None = None,
        short_description: str | None = None,
        media_url: str | None = None,
        project_type: str | None = None,
        industry: str | None = None,
        category: str | None = None,
        media_type: str | None = None,
        title_pl: str | None = None,
        short_description_pl: str | None = None,
        demo_url: str | None = None,
        github_repo: str | None = None,
        case_study_post: str | None = None,
        created_at: str | None = None,
        tag_names: list[str] | None = None,
    ) -> dict[str, Any]:
        project_id = _check_id(project_id)
        payload = _build_payload(
            title=title,
            short_description=short_description,
            media_url=media_url,
            project_type=project_type,
            industry=industry,
            category=category,
            media_type=media_type,
            title_pl=title_pl,
            short_description_pl=short_description_pl,
            demo_url=demo_url,
            github_repo=github_repo,
            case_study_post=case_study_post,
            created_at=created_at,
            tag_names=tag_names,
        )
        if not payload:
            raise InvalidArgument("Nie podano zadnego pola do zmiany.")
        return await client.update_project(project_id, payload)

    @server.tool(
        description="Usuwa projekt o podanym id. Operacja nieodwracalna.",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True),
    )
    @_expected_failures
    async def delete_project(project_id: int) -> str:
        project_id = _check_id(project_id)
        await client.delete_project(project_id)
        return f"Projekt {project_id} zostal usuniety."
