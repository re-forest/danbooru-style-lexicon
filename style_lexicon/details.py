"""Deterministic multi-ID detail retrieval for the Hermes Get Tool."""

from __future__ import annotations

from dataclasses import dataclass

from .errors import RetrievalQueryError
from .models import LexiconEntry, LexiconSnapshot


@dataclass(frozen=True, slots=True)
class DetailedEntry:
    id: str
    tag: str
    definition_short: str
    krea2_nl: str | None
    emission_status: str
    nl_status: str
    prompt_slot: str
    axes: tuple[str, ...]
    related_ids: tuple[str, ...]
    related_emittable_ids: tuple[str, ...]
    opposes_ids: tuple[str, ...]
    quality_flags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EntryRelationship:
    source_id: str
    target_id: str
    types: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GetResult:
    data_checkpoint: str
    entries: tuple[DetailedEntry, ...]
    relationships: tuple[EntryRelationship, ...]
    unknown_ids: tuple[str, ...]


def get_lexicon_entries(
    snapshot: LexiconSnapshot,
    ids: tuple[str, ...] | list[str],
) -> GetResult:
    """Return complete factual entry data for 1 to 12 exact IDs."""

    requested_ids = _validate_ids(ids)
    requested_set = frozenset(requested_ids)
    entries: list[DetailedEntry] = []
    relationships: list[EntryRelationship] = []
    unknown_ids: list[str] = []

    for entry_id in requested_ids:
        entry = snapshot.get(entry_id)
        if entry is None:
            unknown_ids.append(entry_id)
            continue
        entries.append(_to_detailed_entry(snapshot, entry))
        relationships.extend(
            _relationships_from_entry(entry, requested_set)
        )

    return GetResult(
        data_checkpoint=snapshot.metadata.checkpoint,
        entries=tuple(entries),
        relationships=tuple(relationships),
        unknown_ids=tuple(unknown_ids),
    )


def _validate_ids(ids: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    if isinstance(ids, (str, bytes)):
        raise RetrievalQueryError("ids must be a list of exact entry IDs")
    try:
        requested_ids = tuple(ids)
    except TypeError as exc:
        raise RetrievalQueryError(
            "ids must be a list of exact entry IDs"
        ) from exc
    if not 1 <= len(requested_ids) <= 12:
        raise RetrievalQueryError("ids must contain 1 to 12 items")
    if any(
        not isinstance(entry_id, str) or not entry_id.strip()
        for entry_id in requested_ids
    ):
        raise RetrievalQueryError("each ID must be a non-empty string")
    if len(set(requested_ids)) != len(requested_ids):
        raise RetrievalQueryError("ids must be unique")
    return requested_ids


def _to_detailed_entry(
    snapshot: LexiconSnapshot, entry: LexiconEntry
) -> DetailedEntry:
    emittable = entry.krea2_emit is True
    return DetailedEntry(
        id=entry.id,
        tag=entry.tag,
        definition_short=entry.definition_short,
        krea2_nl=entry.krea2_nl if emittable else None,
        emission_status="emittable" if emittable else "not_emittable",
        nl_status=entry.nl_status,
        prompt_slot=entry.prompt_slot,
        axes=entry.axes,
        related_ids=entry.related_ids,
        related_emittable_ids=tuple(
            related_id
            for related_id in entry.related_ids
            if related_id in snapshot.active_ids
        ),
        opposes_ids=entry.opposes_ids,
        quality_flags=entry.quality_flags,
    )


def _relationships_from_entry(
    entry: LexiconEntry, requested_ids: frozenset[str]
) -> tuple[EntryRelationship, ...]:
    target_types: dict[str, list[str]] = {}
    for target_id in entry.opposes_ids:
        if target_id in requested_ids:
            target_types.setdefault(target_id, []).append("opposes")
    for target_id in entry.related_ids:
        if target_id in requested_ids:
            target_types.setdefault(target_id, []).append("related")
    return tuple(
        EntryRelationship(
            source_id=entry.id,
            target_id=target_id,
            types=tuple(types),
        )
        for target_id, types in target_types.items()
    )
