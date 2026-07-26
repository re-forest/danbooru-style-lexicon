"""Deterministic English lexical retrieval over a validated snapshot."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .errors import RetrievalQueryError
from .models import LexiconEntry, LexiconSnapshot

MATCH_TIERS = {
    "keyword": 1,
    "literal_phrase": 2,
    "identifier_exact": 3,
}
FIELD_PRIORITY = {
    "identifier": 4,
    "krea2_nl": 3,
    "definition_short": 2,
    "axes": 1,
}
SLOT_PRIORITY = {
    "none": 0,
    "either_compatible": 1,
    "direct": 2,
}
ALLOWED_PREFERRED_SLOTS = frozenset({"style", "scene", "camera", "either"})
STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "in",
        "into",
        "is",
        "it",
        "of",
        "on",
        "or",
        "than",
        "the",
        "to",
        "using",
        "where",
        "with",
        "without",
    }
)
GENERIC_KEYWORDS = frozenset(
    {
        "aesthetic",
        "art",
        "artistic",
        "atmospheric",
        "beautiful",
        "camera",
        "color",
        "colors",
        "composition",
        "detailed",
        "image",
        "lighting",
        "lens",
        "rendering",
        "scene",
        "soft",
        "style",
        "visual",
    }
)
BASELINE_QUALITY_FLAG = "needs_nl_review"
DATA_QUALITY = "llm_draft_unreviewed"
_SEPARATOR_RE = re.compile(r"[_\-\s]+")
_PUNCTUATION_RE = re.compile(r"[^\w\s]", flags=re.UNICODE)


def normalize_text(value: str) -> str:
    """Return the stable v1 comparison form for English lexical retrieval."""

    normalized = unicodedata.normalize("NFKC", value).lower()
    normalized = _SEPARATOR_RE.sub(" ", normalized)
    normalized = _PUNCTUATION_RE.sub(" ", normalized)
    return " ".join(normalized.split())


def tokenize(value: str) -> tuple[str, ...]:
    """Tokenize normalized text while preserving source order."""

    normalized = normalize_text(value)
    return tuple(normalized.split()) if normalized else ()


def meaningful_tokens(value: str) -> tuple[str, ...]:
    """Remove fixed stop words and visually generic ranking words."""

    return tuple(
        token
        for token in tokenize(value)
        if token not in STOP_WORDS and token not in GENERIC_KEYWORDS
    )


def _negated_indexes(tokens: tuple[str, ...]) -> frozenset[int]:
    negated: set[int] = set()
    for index, token in enumerate(tokens):
        if token == "not" and index + 1 < len(tokens):
            if tokens[index + 1] == "only":
                continue
            negated.update(range(index + 1, min(index + 5, len(tokens))))
        elif token in {"no", "without"}:
            negated.update(range(index + 1, min(index + 5, len(tokens))))
        elif (
            token == "rather"
            and index + 1 < len(tokens)
            and tokens[index + 1] == "than"
        ):
            negated.update(range(index + 2, min(index + 6, len(tokens))))
    return frozenset(negated)


def positive_tokens(value: str) -> frozenset[str]:
    """Return tokens outside a small, deterministic negation window."""

    tokens = tokenize(value)
    negated = _negated_indexes(tokens)
    return frozenset(
        token
        for index, token in enumerate(tokens)
        if index not in negated
    )


def phrase_in_positive_context(phrase: str, text: str) -> bool:
    """Check literal token phrase occurrence outside the negation window."""

    phrase_tokens = tokenize(phrase)
    text_tokens = tokenize(text)
    if not phrase_tokens or len(phrase_tokens) > len(text_tokens):
        return False
    negated = _negated_indexes(text_tokens)
    for index in range(len(text_tokens) - len(phrase_tokens) + 1):
        window = text_tokens[index : index + len(phrase_tokens)]
        window_indexes = range(index, index + len(phrase_tokens))
        if window == phrase_tokens and not any(
            item in negated for item in window_indexes
        ):
            return True
    return False


@dataclass(frozen=True, slots=True)
class SearchCandidate:
    id: str
    prompt_slot: str
    axes: tuple[str, ...]
    krea2_nl: str
    match_type: str
    matched_search_terms: tuple[str, ...]
    matched_terms: tuple[str, ...]
    matched_fields: tuple[str, ...]
    preferred_slot_match: str
    preferred_axes_matched: tuple[str, ...]
    core: bool
    additional_quality_flags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SearchTermCoverage:
    search_term: str
    candidate_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BlockedMatch:
    id: str
    status: str
    quality_flags: tuple[str, ...]
    related_emittable_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ContrastSignal:
    ids: tuple[str, str]
    relationship_types: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SearchResult:
    data_checkpoint: str
    data_quality: str
    candidates: tuple[SearchCandidate, ...]
    search_term_coverage: tuple[SearchTermCoverage, ...]
    unmatched_search_terms: tuple[str, ...]
    contrast_signals: tuple[ContrastSignal, ...]
    blocked_matches: tuple[BlockedMatch, ...]


@dataclass(frozen=True, slots=True)
class _IndexedEntry:
    entry: LexiconEntry
    identifier: str
    identifier_tokens: frozenset[str]
    nl: str
    nl_tokens: frozenset[str]
    definition: str
    definition_tokens: frozenset[str]
    axes: tuple[str, ...]
    axis_tokens: frozenset[str]


@dataclass(frozen=True, slots=True)
class _Evidence:
    match_type: str
    matched_terms: frozenset[str]
    matched_fields: frozenset[str]


@dataclass(slots=True)
class _CandidateAggregate:
    indexed: _IndexedEntry
    evidence_by_term: dict[str, _Evidence]


class LexiconSearchIndex:
    """Immutable-by-convention indexes and deterministic retrieval behavior."""

    def __init__(self, snapshot: LexiconSnapshot):
        self.snapshot = snapshot
        self.known_axes = frozenset(
            axis for entry in snapshot.entries for axis in entry.axes
        )
        self.active = tuple(
            self._index_entry(entry) for entry in snapshot.active_entries
        )
        self.blocked = tuple(
            self._index_entry(entry) for entry in snapshot.blocked_entries
        )

    def search(
        self,
        search_terms: tuple[str, ...] | list[str],
        *,
        preferred_slots: tuple[str, ...] | list[str] = (),
        preferred_axes: tuple[str, ...] | list[str] = (),
        limit: int = 8,
    ) -> SearchResult:
        """Search active entries and report direct blocked identifier matches."""

        terms, slots, axes = self._validate_query(
            search_terms, preferred_slots, preferred_axes, limit
        )
        aggregates: dict[str, _CandidateAggregate] = {}
        blocked_by_id: dict[str, BlockedMatch] = {}

        for original_term in terms:
            normalized_term = normalize_text(original_term)
            for indexed in self.active:
                evidence = self._match(indexed, normalized_term)
                if evidence is None:
                    continue
                aggregate = aggregates.setdefault(
                    indexed.entry.id,
                    _CandidateAggregate(indexed=indexed, evidence_by_term={}),
                )
                aggregate.evidence_by_term[original_term] = evidence

            for indexed in self.blocked:
                if normalized_term != indexed.identifier:
                    continue
                entry = indexed.entry
                related_active = tuple(
                    related_id
                    for related_id in entry.related_ids
                    if related_id in self.snapshot.active_ids
                )
                blocked_by_id[entry.id] = BlockedMatch(
                    id=entry.id,
                    status="not_emittable",
                    quality_flags=entry.quality_flags,
                    related_emittable_ids=related_active,
                )

        deduplicated = self._deduplicate(
            tuple(aggregates.values()), slots, axes
        )
        ordered = sorted(
            deduplicated,
            key=lambda item: self._sort_key(item, slots, axes),
        )

        required_ids: set[str] = set()
        for term in terms:
            per_term = [
                item for item in ordered if term in item.evidence_by_term
            ]
            if per_term:
                required_ids.add(per_term[0].indexed.entry.id)

        selected_ids = [
            item.indexed.entry.id
            for item in ordered
            if item.indexed.entry.id in required_ids
        ]
        selected_set = set(selected_ids)
        for item in ordered:
            entry_id = item.indexed.entry.id
            if len(selected_ids) >= limit:
                break
            if entry_id not in selected_set:
                selected_ids.append(entry_id)
                selected_set.add(entry_id)

        aggregate_by_id = {
            item.indexed.entry.id: item for item in deduplicated
        }
        selected = tuple(aggregate_by_id[entry_id] for entry_id in selected_ids)
        candidates = tuple(
            self._to_candidate(item, terms, slots, axes) for item in selected
        )
        coverage = tuple(
            SearchTermCoverage(
                search_term=term,
                candidate_ids=tuple(
                    item.indexed.entry.id
                    for item in selected
                    if term in item.evidence_by_term
                ),
            )
            for term in terms
            if any(term in item.evidence_by_term for item in selected)
        )
        covered_terms = {item.search_term for item in coverage}

        return SearchResult(
            data_checkpoint=self.snapshot.metadata.checkpoint,
            data_quality=DATA_QUALITY,
            candidates=candidates,
            search_term_coverage=coverage,
            unmatched_search_terms=tuple(
                term for term in terms if term not in covered_terms
            ),
            contrast_signals=self._contrast_signals(selected),
            blocked_matches=tuple(
                blocked_by_id[key] for key in sorted(blocked_by_id)
            ),
        )

    def _validate_query(
        self,
        search_terms: tuple[str, ...] | list[str],
        preferred_slots: tuple[str, ...] | list[str],
        preferred_axes: tuple[str, ...] | list[str],
        limit: int,
    ) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
        if isinstance(search_terms, (str, bytes)):
            raise RetrievalQueryError("search_terms must be a list of strings")
        terms = tuple(search_terms)
        if not 1 <= len(terms) <= 8:
            raise RetrievalQueryError("search_terms must contain 1 to 8 items")
        if any(not isinstance(term, str) or not term.strip() for term in terms):
            raise RetrievalQueryError(
                "each search term must be a non-empty string"
            )
        if len({normalize_text(term) for term in terms}) != len(terms):
            raise RetrievalQueryError(
                "search_terms must be unique after normalization"
            )
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise RetrievalQueryError("limit must be an integer")
        if not 1 <= limit <= 12:
            raise RetrievalQueryError("limit must be between 1 and 12")
        if limit < len(terms):
            raise RetrievalQueryError(
                "limit must be at least the number of search_terms"
            )

        slots = tuple(preferred_slots)
        if any(slot not in ALLOWED_PREFERRED_SLOTS for slot in slots):
            raise RetrievalQueryError("preferred_slots contains an unknown slot")
        if len(set(slots)) != len(slots):
            raise RetrievalQueryError("preferred_slots must be unique")

        axes = tuple(preferred_axes)
        if any(axis not in self.known_axes for axis in axes):
            raise RetrievalQueryError("preferred_axes contains an unknown axis")
        if len(set(axes)) != len(axes):
            raise RetrievalQueryError("preferred_axes must be unique")
        return terms, slots, axes

    @staticmethod
    def _index_entry(entry: LexiconEntry) -> _IndexedEntry:
        identifier = normalize_text(entry.id)
        nl = normalize_text(entry.krea2_nl or "")
        definition = normalize_text(entry.definition_short)
        axes = tuple(normalize_text(axis) for axis in entry.axes)
        return _IndexedEntry(
            entry=entry,
            identifier=identifier,
            identifier_tokens=frozenset(tokenize(identifier)),
            nl=nl,
            nl_tokens=positive_tokens(nl),
            definition=definition,
            definition_tokens=positive_tokens(definition),
            axes=axes,
            axis_tokens=frozenset(
                token for axis in axes for token in tokenize(axis)
            ),
        )

    @staticmethod
    def _match(
        indexed: _IndexedEntry, normalized_term: str
    ) -> _Evidence | None:
        term_tokens = tuple(
            token
            for token in tokenize(normalized_term)
            if token not in STOP_WORDS and token not in GENERIC_KEYWORDS
        )
        if normalized_term == indexed.identifier:
            return _Evidence(
                match_type="identifier_exact",
                matched_terms=frozenset(term_tokens),
                matched_fields=frozenset({"identifier"}),
            )
        if not term_tokens:
            return None

        phrase_fields = {
            "identifier": indexed.identifier,
            "krea2_nl": indexed.nl,
            "definition_short": indexed.definition,
        }
        if len(tokenize(normalized_term)) >= 2:
            phrase_matches = {
                field
                for field, text in phrase_fields.items()
                if phrase_in_positive_context(normalized_term, text)
            }
            if any(
                phrase_in_positive_context(normalized_term, axis)
                for axis in indexed.axes
            ):
                phrase_matches.add("axes")
            if phrase_matches:
                return _Evidence(
                    match_type="literal_phrase",
                    matched_terms=frozenset(term_tokens),
                    matched_fields=frozenset(phrase_matches),
                )

        term_set = frozenset(term_tokens)
        token_fields = {
            "identifier": indexed.identifier_tokens,
            "krea2_nl": indexed.nl_tokens,
            "definition_short": indexed.definition_tokens,
            "axes": indexed.axis_tokens,
        }
        overlaps = {
            field: term_set & field_tokens
            for field, field_tokens in token_fields.items()
        }
        all_overlap = frozenset().union(*overlaps.values())
        identifying_overlap = term_set & (
            indexed.identifier_tokens | indexed.axis_tokens
        )
        if len(all_overlap) < 2 and not identifying_overlap:
            return None
        return _Evidence(
            match_type="keyword",
            matched_terms=all_overlap,
            matched_fields=frozenset(
                field for field, overlap in overlaps.items() if overlap
            ),
        )

    def _deduplicate(
        self,
        aggregates: tuple[_CandidateAggregate, ...],
        preferred_slots: tuple[str, ...],
        preferred_axes: tuple[str, ...],
    ) -> tuple[_CandidateAggregate, ...]:
        ordered = sorted(
            aggregates,
            key=lambda item: self._sort_key(
                item, preferred_slots, preferred_axes
            ),
        )
        representatives: list[_CandidateAggregate] = []
        by_tag: dict[str, _CandidateAggregate] = {}
        by_nl: dict[str, _CandidateAggregate] = {}
        for item in ordered:
            existing = by_tag.get(item.indexed.identifier)
            if existing is None and item.indexed.nl:
                existing = by_nl.get(item.indexed.nl)
            if existing is None:
                representatives.append(item)
                by_tag[item.indexed.identifier] = item
                if item.indexed.nl:
                    by_nl[item.indexed.nl] = item
                continue
            for term, evidence in item.evidence_by_term.items():
                previous = existing.evidence_by_term.get(term)
                if previous is None or self._evidence_key(
                    evidence
                ) > self._evidence_key(previous):
                    existing.evidence_by_term[term] = evidence
        return tuple(representatives)

    def _sort_key(
        self,
        aggregate: _CandidateAggregate,
        preferred_slots: tuple[str, ...],
        preferred_axes: tuple[str, ...],
    ) -> tuple[object, ...]:
        best = max(
            aggregate.evidence_by_term.values(),
            key=self._evidence_key,
        )
        slot_match = self._slot_match(
            aggregate.indexed.entry.prompt_slot, preferred_slots
        )
        axes_matched = self._preferred_axes(
            aggregate.indexed.entry, preferred_axes
        )
        return (
            -MATCH_TIERS[best.match_type],
            -len(best.matched_terms),
            -max(FIELD_PRIORITY[field] for field in best.matched_fields),
            -SLOT_PRIORITY[slot_match],
            -len(axes_matched),
            -(aggregate.indexed.entry.id in self.snapshot.core_ids),
            aggregate.indexed.entry.id,
        )

    @staticmethod
    def _evidence_key(evidence: _Evidence) -> tuple[int, int, int]:
        return (
            MATCH_TIERS[evidence.match_type],
            len(evidence.matched_terms),
            max(FIELD_PRIORITY[field] for field in evidence.matched_fields),
        )

    @staticmethod
    def _slot_match(
        prompt_slot: str, preferred_slots: tuple[str, ...]
    ) -> str:
        if prompt_slot in preferred_slots:
            return "direct"
        if preferred_slots and prompt_slot == "either":
            return "either_compatible"
        return "none"

    @staticmethod
    def _preferred_axes(
        entry: LexiconEntry, preferred_axes: tuple[str, ...]
    ) -> tuple[str, ...]:
        entry_axes = frozenset(entry.axes)
        return tuple(axis for axis in preferred_axes if axis in entry_axes)

    def _to_candidate(
        self,
        aggregate: _CandidateAggregate,
        search_terms: tuple[str, ...],
        preferred_slots: tuple[str, ...],
        preferred_axes: tuple[str, ...],
    ) -> SearchCandidate:
        best = max(
            aggregate.evidence_by_term.values(),
            key=self._evidence_key,
        )
        matched_terms = frozenset().union(
            *(
                evidence.matched_terms
                for evidence in aggregate.evidence_by_term.values()
            )
        )
        matched_fields = frozenset().union(
            *(
                evidence.matched_fields
                for evidence in aggregate.evidence_by_term.values()
            )
        )
        entry = aggregate.indexed.entry
        return SearchCandidate(
            id=entry.id,
            prompt_slot=entry.prompt_slot,
            axes=entry.axes,
            krea2_nl=entry.krea2_nl or "",
            match_type=best.match_type,
            matched_search_terms=tuple(
                term for term in search_terms if term in aggregate.evidence_by_term
            ),
            matched_terms=tuple(sorted(matched_terms)),
            matched_fields=tuple(
                field
                for field in FIELD_PRIORITY
                if field in matched_fields
            ),
            preferred_slot_match=self._slot_match(
                entry.prompt_slot, preferred_slots
            ),
            preferred_axes_matched=self._preferred_axes(
                entry, preferred_axes
            ),
            core=entry.id in self.snapshot.core_ids,
            additional_quality_flags=tuple(
                flag
                for flag in entry.quality_flags
                if flag != BASELINE_QUALITY_FLAG
            ),
        )

    def _contrast_signals(
        self, selected: tuple[_CandidateAggregate, ...]
    ) -> tuple[ContrastSignal, ...]:
        selected_ids = frozenset(
            item.indexed.entry.id for item in selected
        )
        signals: list[ContrastSignal] = []
        for left_index, left in enumerate(selected):
            left_entry = left.indexed.entry
            for right in selected[left_index + 1 :]:
                right_entry = right.indexed.entry
                if right_entry.id not in selected_ids:
                    continue
                types: list[str] = []
                if (
                    right_entry.id in left_entry.opposes_ids
                    or left_entry.id in right_entry.opposes_ids
                ):
                    types.append("opposes")
                if (
                    right_entry.id in left_entry.related_ids
                    or left_entry.id in right_entry.related_ids
                ):
                    types.append("related")
                if "opposes" in types:
                    signals.append(
                        ContrastSignal(
                            ids=tuple(sorted((left_entry.id, right_entry.id))),
                            relationship_types=tuple(types),
                        )
                    )
        return tuple(sorted(signals, key=lambda signal: signal.ids))
