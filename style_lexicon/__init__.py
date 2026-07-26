"""Core data-contract support for the Hermes style lexicon Plugin."""

from .errors import (
    LexiconLoadError,
    LexiconValidationError,
    RetrievalQueryError,
    ValidationIssue,
)
from .details import (
    DetailedEntry,
    EntryRelationship,
    GetResult,
    get_lexicon_entries,
)
from .loader import load_lexicon, load_packaged_lexicon
from .models import LexiconEntry, LexiconMetadata, LexiconSnapshot
from .retrieval import (
    BlockedMatch,
    ContrastSignal,
    LexiconSearchIndex,
    SearchCandidate,
    SearchResult,
    SearchTermCoverage,
    meaningful_tokens,
    normalize_text,
    phrase_in_positive_context,
    positive_tokens,
    tokenize,
)
from .serialization import get_result_to_dict, search_result_to_dict

__all__ = [
    "BlockedMatch",
    "ContrastSignal",
    "DetailedEntry",
    "EntryRelationship",
    "GetResult",
    "LexiconEntry",
    "LexiconLoadError",
    "LexiconMetadata",
    "LexiconSearchIndex",
    "LexiconSnapshot",
    "LexiconValidationError",
    "RetrievalQueryError",
    "SearchCandidate",
    "SearchResult",
    "SearchTermCoverage",
    "ValidationIssue",
    "load_lexicon",
    "load_packaged_lexicon",
    "get_lexicon_entries",
    "get_result_to_dict",
    "meaningful_tokens",
    "normalize_text",
    "phrase_in_positive_context",
    "positive_tokens",
    "search_result_to_dict",
    "tokenize",
]
