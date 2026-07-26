#!/usr/bin/env python3
"""Build the deterministic CP5 Hermes Plugin release archive."""

from __future__ import annotations

import argparse
from pathlib import Path

from release_support import archive_sha256, build_release


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output ZIP path (default: dist/<plugin>-<version>.zip)",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    version = _plugin_version(repo_root / "plugin.yaml")
    output = args.output or (
        repo_root / "dist" / f"danbooru-style-lexicon-{version}.zip"
    )
    manifest = build_release(repo_root, output)
    print(f"Built: {output.resolve()}")
    print(f"Archive SHA-256: {archive_sha256(output)}")
    print(f"Checkpoint: {manifest['checkpoint']}")
    print(f"Runtime files: {len(manifest['files'])}")
    return 0


def _plugin_version(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("version:"):
            return line.split(":", 1)[1].strip().strip("\"'")
    raise RuntimeError("plugin.yaml has no version")


if __name__ == "__main__":
    raise SystemExit(main())
