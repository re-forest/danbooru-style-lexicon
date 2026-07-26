"""Hermes Plugin registration for the Krea2 Turbo style lexicon."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..style_lexicon import LexiconLoadError

from .schemas import (
    GET_SCHEMA,
    GET_TOOL_NAME,
    SEARCH_SCHEMA,
    SEARCH_TOOL_NAME,
    TOOLSET_NAME,
)
from .tools import create_handlers

SEARCH_DESCRIPTION = (
    "Search optional Krea2 Turbo style-language evidence by English concept."
)
GET_DESCRIPTION = (
    "Retrieve factual details for exact style lexicon IDs."
)
SKILL_NAME = "expand-krea2-style"
SKILL_DESCRIPTION = (
    "Expand simple visual requests into clean English Krea2 Turbo prompt "
    "language using optional lexicon evidence."
)


def register(ctx: Any) -> None:
    """Hermes entry point used by the repository-root shim."""

    register_from_directory(ctx, Path(__file__).resolve().parents[1])


def register_from_directory(ctx: Any, plugin_dir: Path) -> None:
    """Register both Tools only after the bundled snapshot fully validates."""

    try:
        handlers = create_handlers(plugin_dir)
    except LexiconLoadError as exc:
        raise RuntimeError(
            "Style lexicon Plugin disabled: bundled lexicon validation "
            f"failed: {exc}"
        ) from exc
    skill_path = plugin_dir / "skills" / SKILL_NAME / "SKILL.md"
    if not skill_path.is_file():
        raise RuntimeError(
            "Style lexicon Plugin disabled: bundled Skill is missing: "
            f"{skill_path}"
        )

    ctx.register_tool(
        name=SEARCH_TOOL_NAME,
        toolset=TOOLSET_NAME,
        schema=SEARCH_SCHEMA,
        handler=handlers.search,
        description=SEARCH_DESCRIPTION,
    )
    ctx.register_tool(
        name=GET_TOOL_NAME,
        toolset=TOOLSET_NAME,
        schema=GET_SCHEMA,
        handler=handlers.get,
        description=GET_DESCRIPTION,
    )
    ctx.register_skill(
        SKILL_NAME,
        skill_path,
        description=SKILL_DESCRIPTION,
    )
