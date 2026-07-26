"""Stable JSON-ready serialization for the public Tool contracts."""

from __future__ import annotations

from typing import Any

from .details import GetResult
from .retrieval import SearchResult


def search_result_to_dict(result: SearchResult) -> dict[str, Any]:
    return {
        "data_checkpoint": result.data_checkpoint,
        "data_quality": result.data_quality,
        "candidates": [
            {
                "id": candidate.id,
                "prompt_slot": candidate.prompt_slot,
                "axes": list(candidate.axes),
                "krea2_nl": candidate.krea2_nl,
                "match_type": candidate.match_type,
                "matched_search_terms": list(
                    candidate.matched_search_terms
                ),
                "matched_terms": list(candidate.matched_terms),
                "matched_fields": list(candidate.matched_fields),
                "preferred_slot_match": candidate.preferred_slot_match,
                "preferred_axes_matched": list(
                    candidate.preferred_axes_matched
                ),
                "core": candidate.core,
                "additional_quality_flags": list(
                    candidate.additional_quality_flags
                ),
            }
            for candidate in result.candidates
        ],
        "search_term_coverage": [
            {
                "search_term": coverage.search_term,
                "candidate_ids": list(coverage.candidate_ids),
            }
            for coverage in result.search_term_coverage
        ],
        "unmatched_search_terms": list(result.unmatched_search_terms),
        "contrast_signals": [
            {
                "ids": list(signal.ids),
                "relationship_types": list(signal.relationship_types),
            }
            for signal in result.contrast_signals
        ],
        "blocked_matches": [
            {
                "id": blocked.id,
                "status": blocked.status,
                "quality_flags": list(blocked.quality_flags),
                "related_emittable_ids": list(
                    blocked.related_emittable_ids
                ),
            }
            for blocked in result.blocked_matches
        ],
    }


def get_result_to_dict(result: GetResult) -> dict[str, Any]:
    return {
        "data_checkpoint": result.data_checkpoint,
        "entries": [
            {
                "id": entry.id,
                "tag": entry.tag,
                "definition_short": entry.definition_short,
                "krea2_nl": entry.krea2_nl,
                "emission_status": entry.emission_status,
                "nl_status": entry.nl_status,
                "prompt_slot": entry.prompt_slot,
                "axes": list(entry.axes),
                "related_ids": list(entry.related_ids),
                "related_emittable_ids": list(
                    entry.related_emittable_ids
                ),
                "opposes_ids": list(entry.opposes_ids),
                "quality_flags": list(entry.quality_flags),
            }
            for entry in result.entries
        ],
        "relationships": [
            {
                "source_id": relationship.source_id,
                "target_id": relationship.target_id,
                "types": list(relationship.types),
            }
            for relationship in result.relationships
        ],
        "unknown_ids": list(result.unknown_ids),
    }
