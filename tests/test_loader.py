from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from style_lexicon import (
    LexiconValidationError,
    load_lexicon,
    load_packaged_lexicon,
)


def make_entry(
    entry_id: str,
    *,
    emit: bool = True,
    slot: str = "style",
    axes: list[str] | None = None,
    related_ids: list[str] | None = None,
    opposes_ids: list[str] | None = None,
    krea2_nl: str | None = None,
    definition_short: str | None = None,
    quality_flags: list[str] | None = None,
) -> dict[str, object]:
    return {
        "id": entry_id,
        "tag": entry_id,
        "danbooru_url": f"https://example.invalid/{entry_id}",
        "danbooru_text": f"Definition source for {entry_id}.",
        "danbooru_translation": None,
        "definition_short": (
            definition_short
            if definition_short is not None
            else f"Short definition for {entry_id}."
        ),
        "axes": axes or ["aesthetic"],
        "prompt_slot": slot,
        "related_ids": related_ids or [],
        "opposes_ids": opposes_ids or [],
        "krea2_nl": (
            krea2_nl
            if krea2_nl is not None
            else f"usable natural-language fragment for {entry_id}"
        ),
        "krea2_emit": emit,
        "nl_status": "draft_auto" if emit else "blocked",
        "source_dataset": "fixture/source",
        "ingest_version": "0.1.0",
        "quality_flags": (
            quality_flags
            if quality_flags is not None
            else (["needs_nl_review"] if emit else ["emit_blocked"])
        ),
    }


def write_fixture(
    root: Path,
    entries: list[dict[str, object]],
    *,
    core_ids: list[str] | None = None,
    metadata_overrides: dict[str, object] | None = None,
    core_overrides: dict[str, dict[str, object]] | None = None,
) -> None:
    root.mkdir(parents=True, exist_ok=True)
    slot_counts = {
        slot: sum(entry["prompt_slot"] == slot for entry in entries)
        for slot in ("style", "scene", "camera", "either", "avoid")
    }
    core_ids = core_ids if core_ids is not None else [
        str(entries[0]["id"])
    ]
    metadata: dict[str, object] = {
        "schema_version": "1.0",
        "ingest_version": "0.1.0",
        "source_dataset": "fixture/source",
        "entry_count": len(entries),
        "active_emit_count": sum(entry["krea2_emit"] is True for entry in entries),
        "blocked_emit_count": sum(
            entry["krea2_emit"] is False for entry in entries
        ),
        "core_count": len(core_ids),
        "final_slot_counts": slot_counts,
        "identity_rules": {"tag_is_dictionary_id": True},
        "checkpoint": "fixture-checkpoint",
        "checkpoint_at": "2026-07-25T00:00:00+00:00",
        "publishable": True,
        "phase": "1-complete",
    }
    if metadata_overrides:
        metadata.update(metadata_overrides)

    core_by_id = {str(entry["id"]): dict(entry) for entry in entries}
    if core_overrides:
        for entry_id, updates in core_overrides.items():
            core_by_id[entry_id].update(updates)
    core_entries = [
        core_by_id.get(entry_id, {"id": entry_id}) for entry_id in core_ids
    ]

    (root / "entries.meta.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (root / "core_entries.json").write_text(
        json.dumps(core_entries, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (root / "entries.jsonl").write_text(
        "\n".join(json.dumps(entry, ensure_ascii=False) for entry in entries)
        + "\n",
        encoding="utf-8",
    )


class LoaderTests(unittest.TestCase):
    def test_packaged_checkpoint_loads(self) -> None:
        snapshot = load_packaged_lexicon()

        self.assertEqual(snapshot.metadata.schema_version, "1.0")
        self.assertEqual(snapshot.metadata.checkpoint, "v0.1.0-checkpoint")
        self.assertEqual(len(snapshot.entries), 568)
        self.assertEqual(len(snapshot.active_ids), 250)
        self.assertEqual(len(snapshot.blocked_ids), 318)
        self.assertEqual(len(snapshot.core_ids), 44)
        self.assertEqual(snapshot.get("anime_coloring").id, "anime_coloring")

    def test_snapshot_and_entries_are_immutable(self) -> None:
        snapshot = load_packaged_lexicon()

        with self.assertRaises(TypeError):
            snapshot.entries_by_id["new"] = snapshot.entries[0]  # type: ignore[index]
        with self.assertRaises(FrozenInstanceError):
            snapshot.entries[0].id = "changed"  # type: ignore[misc]
        with self.assertRaises(TypeError):
            snapshot.metadata.final_slot_counts["style"] = 0  # type: ignore[index]

    def test_active_and_blocked_entries_preserve_source_order(self) -> None:
        snapshot = load_packaged_lexicon()

        expected_active = tuple(
            entry for entry in snapshot.entries if entry.krea2_emit
        )
        expected_blocked = tuple(
            entry for entry in snapshot.entries if not entry.krea2_emit
        )
        self.assertEqual(snapshot.active_entries, expected_active)
        self.assertEqual(snapshot.blocked_entries, expected_blocked)

    def test_unsupported_schema_fails_closed(self) -> None:
        self._assert_fixture_issue(
            [make_entry("one")],
            "unsupported_schema",
            metadata_overrides={"schema_version": "2.0"},
        )

    def test_unpublishable_snapshot_fails_closed(self) -> None:
        self._assert_fixture_issue(
            [make_entry("one")],
            "snapshot_not_publishable",
            metadata_overrides={"publishable": False},
        )

    def test_duplicate_id_fails_closed(self) -> None:
        self._assert_fixture_issue(
            [make_entry("one"), make_entry("one")],
            "duplicate_id",
        )

    def test_identifier_mismatch_fails_closed(self) -> None:
        entry = make_entry("one")
        entry["tag"] = "different"
        self._assert_fixture_issue([entry], "identity_mismatch")

    def test_emittable_entry_requires_krea2_nl(self) -> None:
        entry = make_entry("one")
        entry["krea2_nl"] = ""
        self._assert_fixture_issue([entry], "missing_emission_text")

    def test_emission_gate_requires_a_real_boolean(self) -> None:
        entry = make_entry("one")
        entry["krea2_emit"] = "true"
        self._assert_fixture_issue([entry], "invalid_bool", core_ids=[])

    def test_unresolved_relationship_fails_closed(self) -> None:
        self._assert_fixture_issue(
            [make_entry("one", related_ids=["missing"])],
            "unresolved_relationship",
        )

    def test_blocked_core_entry_fails_closed(self) -> None:
        self._assert_fixture_issue(
            [make_entry("blocked", emit=False, slot="avoid")],
            "blocked_core_entry",
        )

    def test_unknown_core_id_fails_closed(self) -> None:
        self._assert_fixture_issue(
            [make_entry("one")],
            "unknown_core_id",
            core_ids=["missing"],
        )

    def test_metadata_count_mismatch_fails_closed(self) -> None:
        self._assert_fixture_issue(
            [make_entry("one")],
            "metadata_count_mismatch",
            metadata_overrides={"entry_count": 2},
        )

    def test_core_entry_content_never_overrides_main_entry(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write_fixture(
                root,
                [make_entry("one")],
                core_overrides={"one": {"definition_short": "stale core copy"}},
            )

            snapshot = load_lexicon(root)

            self.assertEqual(
                snapshot.get("one").definition_short,
                "Short definition for one.",
            )

    def test_invalid_jsonl_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write_fixture(root, [make_entry("one")])
            (root / "entries.jsonl").write_text("{not-json}\n", encoding="utf-8")

            with self.assertRaises(LexiconValidationError) as caught:
                load_lexicon(root)

            self.assertIn(
                "invalid_jsonl",
                {issue.code for issue in caught.exception.issues},
            )

    def test_missing_required_file_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write_fixture(root, [make_entry("one")])
            (root / "entries.jsonl").unlink()

            with self.assertRaises(LexiconValidationError) as caught:
                load_lexicon(root)

            self.assertIn(
                "file_read_error",
                {issue.code for issue in caught.exception.issues},
            )

    def test_null_metadata_fails_with_validation_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write_fixture(root, [make_entry("one")])
            (root / "entries.meta.json").write_text("null\n", encoding="utf-8")

            with self.assertRaises(LexiconValidationError) as caught:
                load_lexicon(root)

            self.assertIn(
                "invalid_type",
                {issue.code for issue in caught.exception.issues},
            )

    def test_null_core_file_fails_with_validation_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write_fixture(root, [make_entry("one")])
            (root / "core_entries.json").write_text("null\n", encoding="utf-8")

            with self.assertRaises(LexiconValidationError) as caught:
                load_lexicon(root)

            self.assertIn(
                "invalid_type",
                {issue.code for issue in caught.exception.issues},
            )

    def test_unknown_axis_fails_closed(self) -> None:
        entry = make_entry("one")
        entry["axes"] = ["not_an_axis"]
        self._assert_fixture_issue([entry], "unknown_axis")

    def test_slot_count_mismatch_fails_closed(self) -> None:
        self._assert_fixture_issue(
            [make_entry("one")],
            "slot_count_mismatch",
            metadata_overrides={
                "final_slot_counts": {
                    "style": 0,
                    "scene": 1,
                    "camera": 0,
                    "either": 0,
                    "avoid": 0,
                }
            },
        )

    def _assert_fixture_issue(
        self,
        entries: list[dict[str, object]],
        expected_code: str,
        *,
        core_ids: list[str] | None = None,
        metadata_overrides: dict[str, object] | None = None,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write_fixture(
                root,
                entries,
                core_ids=core_ids,
                metadata_overrides=metadata_overrides,
            )

            with self.assertRaises(LexiconValidationError) as caught:
                load_lexicon(root)

            codes = {issue.code for issue in caught.exception.issues}
            self.assertIn(expected_code, codes)


if __name__ == "__main__":
    unittest.main()
