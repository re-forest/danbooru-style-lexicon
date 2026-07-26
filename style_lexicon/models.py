"""Immutable models for an already-validated lexicon snapshot."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping


@dataclass(frozen=True, slots=True)
class LexiconEntry:
    """One normalized Phase 1 lexicon entry."""

    id: str
    tag: str
    danbooru_url: str
    danbooru_text: str
    danbooru_translation: str | None
    definition_short: str
    axes: tuple[str, ...]
    prompt_slot: str
    related_ids: tuple[str, ...]
    opposes_ids: tuple[str, ...]
    krea2_nl: str | None
    krea2_emit: bool
    nl_status: str
    source_dataset: str
    ingest_version: str
    quality_flags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LexiconMetadata:
    """Metadata used by the runtime and compatibility checks."""

    schema_version: str
    ingest_version: str
    checkpoint: str
    checkpoint_at: str
    phase: str
    publishable: bool
    source_dataset: str
    entry_count: int
    active_emit_count: int
    blocked_emit_count: int
    core_count: int
    final_slot_counts: Mapping[str, int]

    @staticmethod
    def freeze_counts(counts: Mapping[str, int]) -> Mapping[str, int]:
        return MappingProxyType(dict(counts))


@dataclass(frozen=True, slots=True)
class LexiconSnapshot:
    """A complete, immutable, internally consistent lexicon snapshot."""

    source_dir: Path
    metadata: LexiconMetadata
    entries: tuple[LexiconEntry, ...]
    entries_by_id: Mapping[str, LexiconEntry]
    core_ids: frozenset[str]
    active_ids: frozenset[str]
    blocked_ids: frozenset[str]

    def get(self, entry_id: str) -> LexiconEntry | None:
        return self.entries_by_id.get(entry_id)

    @property
    def active_entries(self) -> tuple[LexiconEntry, ...]:
        return tuple(entry for entry in self.entries if entry.krea2_emit is True)

    @property
    def blocked_entries(self) -> tuple[LexiconEntry, ...]:
        return tuple(entry for entry in self.entries if entry.krea2_emit is False)
