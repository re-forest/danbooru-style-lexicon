"""Hermes handlers backed by one validated, startup-loaded snapshot."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..style_lexicon import (
    LexiconSearchIndex,
    LexiconSnapshot,
    RetrievalQueryError,
    get_lexicon_entries,
    get_result_to_dict,
    load_lexicon,
    search_result_to_dict,
)

SEARCH_FIELDS = frozenset(
    {"search_terms", "preferred_slots", "preferred_axes", "limit"}
)
GET_FIELDS = frozenset({"ids"})


@dataclass(frozen=True, slots=True)
class StyleLexiconHandlers:
    """Two JSON-string handlers sharing one immutable snapshot and index."""

    snapshot: LexiconSnapshot
    search_index: LexiconSearchIndex

    def search(self, params: dict[str, Any], **kwargs: Any) -> str:
        del kwargs
        try:
            _validate_object(params, SEARCH_FIELDS)
            if "search_terms" not in params:
                raise RetrievalQueryError("search_terms is required")
            result = self.search_index.search(
                _require_list(params, "search_terms"),
                preferred_slots=_optional_list(
                    params, "preferred_slots"
                ),
                preferred_axes=_optional_list(params, "preferred_axes"),
                limit=params.get("limit", 8),
            )
        except RetrievalQueryError as exc:
            return _error_json("invalid_request", str(exc))
        return _json(search_result_to_dict(result))

    def get(self, params: dict[str, Any], **kwargs: Any) -> str:
        del kwargs
        try:
            _validate_object(params, GET_FIELDS)
            if "ids" not in params:
                raise RetrievalQueryError("ids is required")
            result = get_lexicon_entries(
                self.snapshot, _require_list(params, "ids")
            )
        except RetrievalQueryError as exc:
            return _error_json("invalid_request", str(exc))
        return _json(get_result_to_dict(result))


def create_handlers(plugin_dir: Path) -> StyleLexiconHandlers:
    """Load and validate the bundled snapshot exactly once."""

    snapshot = load_lexicon(plugin_dir / "data" / "lexicon")
    return StyleLexiconHandlers(
        snapshot=snapshot,
        search_index=LexiconSearchIndex(snapshot),
    )


def _validate_object(params: object, allowed_fields: frozenset[str]) -> None:
    if not isinstance(params, dict):
        raise RetrievalQueryError("Tool input must be a JSON object")
    unknown = sorted(set(params) - allowed_fields)
    if unknown:
        raise RetrievalQueryError(
            f"unknown input field(s): {', '.join(unknown)}"
        )


def _require_list(params: dict[str, Any], field: str) -> list[Any]:
    value = params[field]
    if not isinstance(value, list):
        raise RetrievalQueryError(f"{field} must be a JSON array")
    return value


def _optional_list(params: dict[str, Any], field: str) -> list[Any]:
    if field not in params:
        return []
    return _require_list(params, field)


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=False,
    )


def _error_json(code: str, message: str) -> str:
    return _json(
        {
            "success": False,
            "error": {
                "code": code,
                "message": message,
            },
        }
    )
