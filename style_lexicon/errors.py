"""Errors raised while loading or validating a lexicon snapshot."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One deterministic validation failure."""

    code: str
    message: str
    location: str | None = None

    def __str__(self) -> str:
        if self.location:
            return f"[{self.code}] {self.location}: {self.message}"
        return f"[{self.code}] {self.message}"


class LexiconLoadError(RuntimeError):
    """Base error for lexicon loading failures."""


class LexiconValidationError(LexiconLoadError):
    """Raised when a snapshot violates one or more data-contract rules."""

    def __init__(self, issues: Iterable[ValidationIssue]):
        collected = tuple(issues)
        if not collected:
            raise ValueError("LexiconValidationError requires at least one issue")
        self.issues = collected
        summary = "\n".join(str(issue) for issue in collected)
        super().__init__(
            f"Lexicon validation failed with {len(collected)} issue(s):\n{summary}"
        )


class RetrievalQueryError(ValueError):
    """Raised when a retrieval request violates the public query contract."""
