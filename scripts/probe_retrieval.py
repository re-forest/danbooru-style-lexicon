#!/usr/bin/env python3
"""Report lexical recall for a fixed, representative English concept set."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from style_lexicon import LexiconSearchIndex, load_packaged_lexicon

PROBE_TERMS = (
    "watercolor painting",
    "thick linework",
    "lineless rendering",
    "monochrome palette",
    "pastel colors",
    "cel shading",
    "soft painterly blending",
    "rim lighting",
    "dramatic backlighting",
    "simple background",
    "gradient background",
    "fisheye lens",
    "close-up portrait",
    "bird eye view",
    "dutch angle",
    "pixel art",
    "ukiyo-e print",
    "oil painting",
    "charcoal drawing",
    "halftone dots",
    "crosshatching shadows",
    "low poly 3d",
    "photorealistic image",
    "sketchy pencil lines",
    "vibrant neon colors",
    "muted colors",
    "cinematic lighting",
    "shallow depth of field",
    "motion blur",
    "chromatic aberration",
)


def main() -> int:
    index = LexiconSearchIndex(load_packaged_lexicon())
    matched = 0
    for term in PROBE_TERMS:
        result = index.search([term], limit=3)
        candidate_labels = tuple(
            f"{candidate.id}:{candidate.match_type}"
            for candidate in result.candidates
        )
        matched += bool(candidate_labels)
        labels = ", ".join(candidate_labels) if candidate_labels else "UNMATCHED"
        print(f"{term:28} -> {labels}")

    unmatched = len(PROBE_TERMS) - matched
    print(
        f"MATCHED {matched}/{len(PROBE_TERMS)}; "
        f"UNMATCHED {unmatched}/{len(PROBE_TERMS)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
