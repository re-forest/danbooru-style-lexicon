"""Build and verify the deterministic Hermes Plugin release bundle."""

from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

PLUGIN_SLUG = "danbooru-style-lexicon"
ARCHIVE_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
MANIFEST_NAME = "release-manifest.json"

RUNTIME_FILES = (
    "INSTALL.md",
    "LICENSE",
    "__init__.py",
    "plugin.yaml",
    "data/lexicon/core_entries.json",
    "data/lexicon/entries.jsonl",
    "data/lexicon/entries.meta.json",
    "hermes_plugin/__init__.py",
    "hermes_plugin/schemas.py",
    "hermes_plugin/tools.py",
    "skills/expand-krea2-style/SKILL.md",
    "skills/expand-krea2-style/agents/openai.yaml",
    "skills/expand-krea2-style/references/examples.md",
    "style_lexicon/__init__.py",
    "style_lexicon/details.py",
    "style_lexicon/errors.py",
    "style_lexicon/loader.py",
    "style_lexicon/models.py",
    "style_lexicon/retrieval.py",
    "style_lexicon/serialization.py",
)


class ReleaseValidationError(RuntimeError):
    """Raised when a release archive violates the CP5 contract."""


def build_release(repo_root: Path, output_path: Path) -> dict[str, Any]:
    """Build a byte-reproducible release archive from an explicit allow-list."""

    root = repo_root.resolve()
    missing = [name for name in RUNTIME_FILES if not (root / name).is_file()]
    if missing:
        raise ReleaseValidationError(
            "release inputs are missing: " + ", ".join(missing)
        )

    file_bytes = {
        name: (root / name).read_bytes()
        for name in sorted(RUNTIME_FILES)
    }
    manifest = _create_manifest(root, file_bytes)
    manifest_bytes = (
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        output_path,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as archive:
        for name, payload in sorted(
            {**file_bytes, MANIFEST_NAME: manifest_bytes}.items()
        ):
            archive.writestr(_zip_info(f"{PLUGIN_SLUG}/{name}"), payload)

    verify_release(output_path)
    return manifest


def verify_release(archive_path: Path) -> dict[str, Any]:
    """Verify paths, contents, hashes, and metadata without extracting."""

    with zipfile.ZipFile(archive_path, "r") as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        expected = [
            f"{PLUGIN_SLUG}/{name}"
            for name in sorted((*RUNTIME_FILES, MANIFEST_NAME))
        ]
        if names != expected:
            raise ReleaseValidationError(
                "archive contents differ from the runtime allow-list"
            )
        for info in infos:
            _validate_archive_path(info.filename)
            if info.date_time != ARCHIVE_TIMESTAMP:
                raise ReleaseValidationError(
                    f"non-deterministic timestamp: {info.filename}"
                )

        manifest_path = f"{PLUGIN_SLUG}/{MANIFEST_NAME}"
        try:
            manifest = json.loads(archive.read(manifest_path))
        except (KeyError, json.JSONDecodeError) as exc:
            raise ReleaseValidationError("invalid release manifest") from exc
        if not isinstance(manifest, dict):
            raise ReleaseValidationError("release manifest must be an object")

        expected_files = manifest.get("files")
        if not isinstance(expected_files, dict):
            raise ReleaseValidationError("manifest files must be an object")
        if sorted(expected_files) != sorted(RUNTIME_FILES):
            raise ReleaseValidationError(
                "manifest file list differs from the runtime allow-list"
            )
        for name in RUNTIME_FILES:
            payload = archive.read(f"{PLUGIN_SLUG}/{name}")
            expected_hash = expected_files[name].get("sha256")
            if _sha256(payload) != expected_hash:
                raise ReleaseValidationError(f"hash mismatch: {name}")
            if len(payload) != expected_files[name].get("size"):
                raise ReleaseValidationError(f"size mismatch: {name}")

    return manifest


def archive_sha256(archive_path: Path) -> str:
    """Return the complete release archive hash."""

    return _sha256(archive_path.read_bytes())


def _create_manifest(
    repo_root: Path,
    file_bytes: dict[str, bytes],
) -> dict[str, Any]:
    plugin_version = _manifest_value(
        file_bytes["plugin.yaml"].decode("utf-8"),
        "version",
    )
    lexicon_metadata = json.loads(
        file_bytes["data/lexicon/entries.meta.json"]
    )
    return {
        "format_version": 1,
        "plugin": PLUGIN_SLUG,
        "plugin_version": plugin_version,
        "schema_version": lexicon_metadata["schema_version"],
        "ingest_version": lexicon_metadata["ingest_version"],
        "checkpoint": lexicon_metadata["checkpoint"],
        "skill_source": "skills/expand-krea2-style/SKILL.md",
        "files": {
            name: {
                "sha256": _sha256(payload),
                "size": len(payload),
            }
            for name, payload in sorted(file_bytes.items())
        },
    }


def _manifest_value(text: str, key: str) -> str:
    match = re.search(
        rf"(?m)^{re.escape(key)}:\s*[\"']?([^\"'\s]+)[\"']?\s*$",
        text,
    )
    if match is None:
        raise ReleaseValidationError(
            f"plugin.yaml is missing scalar {key!r}"
        )
    return match.group(1)


def _zip_info(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, ARCHIVE_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    return info


def _validate_archive_path(name: str) -> None:
    if "\\" in name:
        raise ReleaseValidationError(f"backslash in archive path: {name}")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise ReleaseValidationError(f"unsafe archive path: {name}")
    if not path.parts or path.parts[0] != PLUGIN_SLUG:
        raise ReleaseValidationError(f"unexpected archive root: {name}")


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()
