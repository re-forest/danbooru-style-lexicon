"""Load and validate the immutable Phase 1 lexicon snapshot."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from .errors import LexiconValidationError, ValidationIssue
from .models import LexiconEntry, LexiconMetadata, LexiconSnapshot

SUPPORTED_SCHEMA_MAJOR = 1

ALLOWED_PROMPT_SLOTS = frozenset({"style", "scene", "camera", "either", "avoid"})
ALLOWED_AXES = frozenset(
    {
        "aesthetic",
        "background",
        "camera",
        "color",
        "format",
        "light",
        "line",
        "medium",
        "other_visual",
        "print_texture",
        "shading",
    }
)

REQUIRED_ENTRY_FIELDS = frozenset(
    {
        "id",
        "tag",
        "danbooru_url",
        "danbooru_text",
        "danbooru_translation",
        "definition_short",
        "axes",
        "prompt_slot",
        "related_ids",
        "opposes_ids",
        "krea2_nl",
        "krea2_emit",
        "nl_status",
        "source_dataset",
        "ingest_version",
        "quality_flags",
    }
)

REQUIRED_META_FIELDS = frozenset(
    {
        "schema_version",
        "ingest_version",
        "source_dataset",
        "entry_count",
        "active_emit_count",
        "blocked_emit_count",
        "core_count",
        "final_slot_counts",
        "identity_rules",
        "checkpoint",
        "checkpoint_at",
        "publishable",
        "phase",
    }
)


def load_packaged_lexicon() -> LexiconSnapshot:
    """Load the lexicon snapshot shipped beside this package."""

    repo_root = Path(__file__).resolve().parents[1]
    return load_lexicon(repo_root / "data" / "lexicon")


def load_lexicon(
    source_dir: str | Path,
    *,
    supported_schema_major: int = SUPPORTED_SCHEMA_MAJOR,
) -> LexiconSnapshot:
    """Load a complete snapshot or raise without returning partial data."""

    root = Path(source_dir).resolve()
    issues: list[ValidationIssue] = []

    metadata_raw = _read_json_object(root / "entries.meta.json", issues, "metadata")
    core_raw = _read_json_value(root / "core_entries.json", issues, "core")
    entries_raw = _read_jsonl(root / "entries.jsonl", issues)

    if issues:
        raise LexiconValidationError(issues)

    assert metadata_raw is not None
    assert entries_raw is not None

    metadata = _validate_metadata(
        metadata_raw,
        issues,
        supported_schema_major=supported_schema_major,
    )
    entries = _validate_entries(entries_raw, metadata_raw, issues)
    core_ids = _validate_core(core_raw, issues)

    if metadata is not None:
        _validate_snapshot_invariants(metadata, entries, core_ids, issues)

    if issues:
        raise LexiconValidationError(issues)

    assert metadata is not None
    entries_by_id = {entry.id: entry for entry in entries}
    active_ids = frozenset(
        entry.id for entry in entries if entry.krea2_emit is True
    )
    blocked_ids = frozenset(
        entry.id for entry in entries if entry.krea2_emit is False
    )

    return LexiconSnapshot(
        source_dir=root,
        metadata=metadata,
        entries=tuple(entries),
        entries_by_id=MappingProxyType(entries_by_id),
        core_ids=frozenset(core_ids),
        active_ids=active_ids,
        blocked_ids=blocked_ids,
    )


def _read_json_object(
    path: Path,
    issues: list[ValidationIssue],
    location: str,
) -> dict[str, Any] | None:
    issue_count = len(issues)
    value = _read_json_value(path, issues, location)
    if value is None:
        if len(issues) == issue_count:
            issues.append(
                ValidationIssue(
                    "invalid_type",
                    "expected a JSON object, got null",
                    location,
                )
            )
        return None
    if not isinstance(value, dict):
        issues.append(
            ValidationIssue(
                "invalid_type",
                "expected a JSON object",
                location,
            )
        )
        return None
    return value


def _read_json_value(
    path: Path,
    issues: list[ValidationIssue],
    location: str,
) -> Any | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        issues.append(ValidationIssue("file_read_error", str(exc), str(path)))
        return None

    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        issues.append(
            ValidationIssue(
                "invalid_json",
                f"{exc.msg} at line {exc.lineno}, column {exc.colno}",
                location,
            )
        )
        return None


def _read_jsonl(
    path: Path,
    issues: list[ValidationIssue],
) -> list[dict[str, Any]] | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        issues.append(ValidationIssue("file_read_error", str(exc), str(path)))
        return None

    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        location = f"entries.jsonl:{line_number}"
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            issues.append(
                ValidationIssue(
                    "invalid_jsonl",
                    f"{exc.msg} at column {exc.colno}",
                    location,
                )
            )
            continue
        if not isinstance(value, dict):
            issues.append(
                ValidationIssue(
                    "invalid_type",
                    "expected each JSONL row to be an object",
                    location,
                )
            )
            continue
        rows.append(value)
    return rows


def _validate_metadata(
    raw: Mapping[str, Any],
    issues: list[ValidationIssue],
    *,
    supported_schema_major: int,
) -> LexiconMetadata | None:
    _require_fields(raw, REQUIRED_META_FIELDS, issues, "metadata")

    schema_version = _required_string(raw, "schema_version", issues, "metadata")
    ingest_version = _required_string(raw, "ingest_version", issues, "metadata")
    checkpoint = _required_string(raw, "checkpoint", issues, "metadata")
    checkpoint_at = _required_string(raw, "checkpoint_at", issues, "metadata")
    phase = _required_string(raw, "phase", issues, "metadata")
    source_dataset = _required_string(raw, "source_dataset", issues, "metadata")
    publishable = _required_bool(raw, "publishable", issues, "metadata")
    entry_count = _required_int(raw, "entry_count", issues, "metadata")
    active_count = _required_int(raw, "active_emit_count", issues, "metadata")
    blocked_count = _required_int(raw, "blocked_emit_count", issues, "metadata")
    core_count = _required_int(raw, "core_count", issues, "metadata")

    if schema_version is not None:
        major = _schema_major(schema_version)
        if major is None:
            issues.append(
                ValidationIssue(
                    "invalid_schema_version",
                    f"expected a dotted numeric version, got {schema_version!r}",
                    "metadata.schema_version",
                )
            )
        elif major != supported_schema_major:
            issues.append(
                ValidationIssue(
                    "unsupported_schema",
                    (
                        f"schema {schema_version!r} is unsupported; "
                        f"expected major version {supported_schema_major}"
                    ),
                    "metadata.schema_version",
                )
            )

    if publishable is False:
        issues.append(
            ValidationIssue(
                "snapshot_not_publishable",
                "Phase 2 requires a publishable Phase 1 checkpoint",
                "metadata.publishable",
            )
        )

    identity_rules = raw.get("identity_rules")
    if not isinstance(identity_rules, dict):
        issues.append(
            ValidationIssue(
                "invalid_type",
                "expected an object",
                "metadata.identity_rules",
            )
        )
    elif identity_rules.get("tag_is_dictionary_id") is not True:
        issues.append(
            ValidationIssue(
                "unsupported_identity_rule",
                "tag_is_dictionary_id must be true",
                "metadata.identity_rules.tag_is_dictionary_id",
            )
        )

    slot_counts_raw = raw.get("final_slot_counts")
    slot_counts: dict[str, int] = {}
    if not isinstance(slot_counts_raw, dict):
        issues.append(
            ValidationIssue(
                "invalid_type",
                "expected an object",
                "metadata.final_slot_counts",
            )
        )
    else:
        for key, value in slot_counts_raw.items():
            if key not in ALLOWED_PROMPT_SLOTS:
                issues.append(
                    ValidationIssue(
                        "unknown_prompt_slot",
                        f"unknown slot {key!r}",
                        "metadata.final_slot_counts",
                    )
                )
            if type(value) is not int or value < 0:
                issues.append(
                    ValidationIssue(
                        "invalid_count",
                        f"expected a non-negative integer for {key!r}",
                        "metadata.final_slot_counts",
                    )
                )
            else:
                slot_counts[key] = value

    required_values = (
        schema_version,
        ingest_version,
        checkpoint,
        checkpoint_at,
        phase,
        source_dataset,
        publishable,
        entry_count,
        active_count,
        blocked_count,
        core_count,
    )
    if any(value is None for value in required_values):
        return None

    return LexiconMetadata(
        schema_version=schema_version,
        ingest_version=ingest_version,
        checkpoint=checkpoint,
        checkpoint_at=checkpoint_at,
        phase=phase,
        publishable=publishable,
        source_dataset=source_dataset,
        entry_count=entry_count,
        active_emit_count=active_count,
        blocked_emit_count=blocked_count,
        core_count=core_count,
        final_slot_counts=LexiconMetadata.freeze_counts(slot_counts),
    )


def _validate_entries(
    rows: Iterable[Mapping[str, Any]],
    metadata_raw: Mapping[str, Any],
    issues: list[ValidationIssue],
) -> list[LexiconEntry]:
    entries: list[LexiconEntry] = []
    seen_ids: set[str] = set()
    source_dataset = metadata_raw.get("source_dataset")

    for row_number, raw in enumerate(rows, start=1):
        location = f"entry[{row_number}]"
        _require_fields(raw, REQUIRED_ENTRY_FIELDS, issues, location)

        entry_id = _required_string(raw, "id", issues, location)
        tag = _required_string(raw, "tag", issues, location)
        danbooru_url = _required_string(raw, "danbooru_url", issues, location)
        danbooru_text = _required_string(raw, "danbooru_text", issues, location)
        definition_short = _required_string(
            raw, "definition_short", issues, location
        )
        prompt_slot = _required_string(raw, "prompt_slot", issues, location)
        krea2_emit = _required_bool(raw, "krea2_emit", issues, location)
        nl_status = _required_string(raw, "nl_status", issues, location)
        entry_source = _required_string(raw, "source_dataset", issues, location)
        ingest_version = _required_string(raw, "ingest_version", issues, location)
        axes = _required_string_list(raw, "axes", issues, location, allow_empty=False)
        related_ids = _required_string_list(
            raw, "related_ids", issues, location, allow_empty=True
        )
        opposes_ids = _required_string_list(
            raw, "opposes_ids", issues, location, allow_empty=True
        )
        quality_flags = _required_string_list(
            raw, "quality_flags", issues, location, allow_empty=True
        )

        translation_raw = raw.get("danbooru_translation")
        if translation_raw is not None and not isinstance(translation_raw, str):
            issues.append(
                ValidationIssue(
                    "invalid_type",
                    "expected a string or null",
                    f"{location}.danbooru_translation",
                )
            )
            danbooru_translation: str | None = None
        else:
            danbooru_translation = translation_raw

        krea2_raw = raw.get("krea2_nl")
        if krea2_raw is not None and not isinstance(krea2_raw, str):
            issues.append(
                ValidationIssue(
                    "invalid_type",
                    "expected a string or null",
                    f"{location}.krea2_nl",
                )
            )
            krea2_nl: str | None = None
        else:
            krea2_nl = krea2_raw

        if entry_id is not None:
            if entry_id in seen_ids:
                issues.append(
                    ValidationIssue(
                        "duplicate_id",
                        f"duplicate ID {entry_id!r}",
                        f"{location}.id",
                    )
                )
            seen_ids.add(entry_id)

        if entry_id is not None and tag is not None and entry_id != tag:
            issues.append(
                ValidationIssue(
                    "identity_mismatch",
                    f"id {entry_id!r} does not equal tag {tag!r}",
                    location,
                )
            )

        if prompt_slot is not None and prompt_slot not in ALLOWED_PROMPT_SLOTS:
            issues.append(
                ValidationIssue(
                    "unknown_prompt_slot",
                    f"unknown slot {prompt_slot!r}",
                    f"{location}.prompt_slot",
                )
            )

        if axes is not None:
            for axis in axes:
                if axis not in ALLOWED_AXES:
                    issues.append(
                        ValidationIssue(
                            "unknown_axis",
                            f"unknown axis {axis!r}",
                            f"{location}.axes",
                        )
                    )

        if (
            krea2_emit is True
            and (krea2_nl is None or not krea2_nl.strip())
        ):
            issues.append(
                ValidationIssue(
                    "missing_emission_text",
                    "emittable entries require non-empty krea2_nl",
                    f"{location}.krea2_nl",
                )
            )

        if (
            entry_source is not None
            and isinstance(source_dataset, str)
            and entry_source != source_dataset
        ):
            issues.append(
                ValidationIssue(
                    "source_dataset_mismatch",
                    (
                        f"entry source {entry_source!r} does not match metadata "
                        f"source {source_dataset!r}"
                    ),
                    f"{location}.source_dataset",
                )
            )

        required_values = (
            entry_id,
            tag,
            danbooru_url,
            danbooru_text,
            definition_short,
            prompt_slot,
            krea2_emit,
            nl_status,
            entry_source,
            ingest_version,
            axes,
            related_ids,
            opposes_ids,
            quality_flags,
        )
        if any(value is None for value in required_values):
            continue

        entries.append(
            LexiconEntry(
                id=entry_id,
                tag=tag,
                danbooru_url=danbooru_url,
                danbooru_text=danbooru_text,
                danbooru_translation=danbooru_translation,
                definition_short=definition_short,
                axes=axes,
                prompt_slot=prompt_slot,
                related_ids=related_ids,
                opposes_ids=opposes_ids,
                krea2_nl=krea2_nl,
                krea2_emit=krea2_emit,
                nl_status=nl_status,
                source_dataset=entry_source,
                ingest_version=ingest_version,
                quality_flags=quality_flags,
            )
        )

    return entries


def _validate_core(
    raw: Any,
    issues: list[ValidationIssue],
) -> tuple[str, ...]:
    if not isinstance(raw, list):
        issues.append(
            ValidationIssue("invalid_type", "expected an array", "core_entries")
        )
        return ()

    core_ids: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(raw):
        location = f"core_entries[{index}]"
        if not isinstance(item, dict):
            issues.append(
                ValidationIssue(
                    "invalid_type",
                    "expected an entry object",
                    location,
                )
            )
            continue
        entry_id = item.get("id")
        if not isinstance(entry_id, str) or not entry_id.strip():
            issues.append(
                ValidationIssue(
                    "invalid_id",
                    "expected a non-empty string ID",
                    f"{location}.id",
                )
            )
            continue
        if entry_id in seen:
            issues.append(
                ValidationIssue(
                    "duplicate_core_id",
                    f"duplicate core ID {entry_id!r}",
                    f"{location}.id",
                )
            )
            continue
        seen.add(entry_id)
        core_ids.append(entry_id)
    return tuple(core_ids)


def _validate_snapshot_invariants(
    metadata: LexiconMetadata,
    entries: list[LexiconEntry],
    core_ids: tuple[str, ...],
    issues: list[ValidationIssue],
) -> None:
    entries_by_id = {entry.id: entry for entry in entries}
    active = [entry for entry in entries if entry.krea2_emit is True]
    blocked = [entry for entry in entries if entry.krea2_emit is False]

    _compare_count(
        "entry_count",
        metadata.entry_count,
        len(entries),
        issues,
    )
    _compare_count(
        "active_emit_count",
        metadata.active_emit_count,
        len(active),
        issues,
    )
    _compare_count(
        "blocked_emit_count",
        metadata.blocked_emit_count,
        len(blocked),
        issues,
    )
    _compare_count(
        "core_count",
        metadata.core_count,
        len(core_ids),
        issues,
    )

    if metadata.active_emit_count + metadata.blocked_emit_count != metadata.entry_count:
        issues.append(
            ValidationIssue(
                "metadata_count_mismatch",
                "active_emit_count + blocked_emit_count must equal entry_count",
                "metadata",
            )
        )

    actual_slots = Counter(entry.prompt_slot for entry in entries)
    expected_slots = dict(metadata.final_slot_counts)
    for slot in ALLOWED_PROMPT_SLOTS:
        expected = expected_slots.get(slot, 0)
        actual = actual_slots.get(slot, 0)
        if expected != actual:
            issues.append(
                ValidationIssue(
                    "slot_count_mismatch",
                    f"metadata says {expected}, loaded {actual}",
                    f"metadata.final_slot_counts.{slot}",
                )
            )

    for entry in entries:
        for field_name, targets in (
            ("related_ids", entry.related_ids),
            ("opposes_ids", entry.opposes_ids),
        ):
            for target in targets:
                if target not in entries_by_id:
                    issues.append(
                        ValidationIssue(
                            "unresolved_relationship",
                            f"target {target!r} does not exist",
                            f"entry[{entry.id}].{field_name}",
                        )
                    )

    for core_id in core_ids:
        entry = entries_by_id.get(core_id)
        if entry is None:
            issues.append(
                ValidationIssue(
                    "unknown_core_id",
                    f"core ID {core_id!r} does not exist",
                    "core_entries",
                )
            )
        elif entry.krea2_emit is not True:
            issues.append(
                ValidationIssue(
                    "blocked_core_entry",
                    f"core ID {core_id!r} is not emittable",
                    "core_entries",
                )
            )


def _compare_count(
    field_name: str,
    expected: int,
    actual: int,
    issues: list[ValidationIssue],
) -> None:
    if expected != actual:
        issues.append(
            ValidationIssue(
                "metadata_count_mismatch",
                f"metadata says {expected}, loaded {actual}",
                f"metadata.{field_name}",
            )
        )


def _require_fields(
    raw: Mapping[str, Any],
    required: frozenset[str],
    issues: list[ValidationIssue],
    location: str,
) -> None:
    for field_name in sorted(required - raw.keys()):
        issues.append(
            ValidationIssue(
                "missing_field",
                f"required field {field_name!r} is missing",
                location,
            )
        )


def _required_string(
    raw: Mapping[str, Any],
    field_name: str,
    issues: list[ValidationIssue],
    location: str,
) -> str | None:
    value = raw.get(field_name)
    if not isinstance(value, str) or not value.strip():
        issues.append(
            ValidationIssue(
                "invalid_string",
                "expected a non-empty string",
                f"{location}.{field_name}",
            )
        )
        return None
    return value


def _required_bool(
    raw: Mapping[str, Any],
    field_name: str,
    issues: list[ValidationIssue],
    location: str,
) -> bool | None:
    value = raw.get(field_name)
    if type(value) is not bool:
        issues.append(
            ValidationIssue(
                "invalid_bool",
                "expected a boolean",
                f"{location}.{field_name}",
            )
        )
        return None
    return value


def _required_int(
    raw: Mapping[str, Any],
    field_name: str,
    issues: list[ValidationIssue],
    location: str,
) -> int | None:
    value = raw.get(field_name)
    if type(value) is not int or value < 0:
        issues.append(
            ValidationIssue(
                "invalid_count",
                "expected a non-negative integer",
                f"{location}.{field_name}",
            )
        )
        return None
    return value


def _required_string_list(
    raw: Mapping[str, Any],
    field_name: str,
    issues: list[ValidationIssue],
    location: str,
    *,
    allow_empty: bool,
) -> tuple[str, ...] | None:
    value = raw.get(field_name)
    if not isinstance(value, list):
        issues.append(
            ValidationIssue(
                "invalid_type",
                "expected an array of strings",
                f"{location}.{field_name}",
            )
        )
        return None

    if not allow_empty and not value:
        issues.append(
            ValidationIssue(
                "empty_array",
                "expected at least one value",
                f"{location}.{field_name}",
            )
        )

    result: list[str] = []
    seen: set[str] = set()
    valid = True
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            valid = False
            issues.append(
                ValidationIssue(
                    "invalid_string",
                    "expected a non-empty string",
                    f"{location}.{field_name}[{index}]",
                )
            )
            continue
        if item in seen:
            valid = False
            issues.append(
                ValidationIssue(
                    "duplicate_list_value",
                    f"duplicate value {item!r}",
                    f"{location}.{field_name}",
                )
            )
            continue
        seen.add(item)
        result.append(item)

    if not valid:
        return None
    return tuple(result)


def _schema_major(version: str) -> int | None:
    parts = version.split(".")
    if not parts or any(not part.isdigit() for part in parts):
        return None
    return int(parts[0])
