"""Validate a packaged or explicitly selected lexicon snapshot."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from style_lexicon import LexiconValidationError, load_lexicon  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source_dir",
        nargs="?",
        type=Path,
        default=REPO_ROOT / "data" / "lexicon",
        help="Directory containing entries.jsonl and companion files",
    )
    args = parser.parse_args()

    try:
        snapshot = load_lexicon(args.source_dir)
    except LexiconValidationError as exc:
        result = {
            "ok": False,
            "source_dir": str(args.source_dir.resolve()),
            "issues": [
                {
                    "code": issue.code,
                    "location": issue.location,
                    "message": issue.message,
                }
                for issue in exc.issues
            ],
        }
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 1

    result = {
        "ok": True,
        "source_dir": str(snapshot.source_dir),
        "schema_version": snapshot.metadata.schema_version,
        "ingest_version": snapshot.metadata.ingest_version,
        "checkpoint": snapshot.metadata.checkpoint,
        "entry_count": len(snapshot.entries),
        "active_emit_count": len(snapshot.active_ids),
        "blocked_emit_count": len(snapshot.blocked_ids),
        "core_count": len(snapshot.core_ids),
    }
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
