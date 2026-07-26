from __future__ import annotations

import unittest

from style_lexicon import (
    RetrievalQueryError,
    get_lexicon_entries,
    get_result_to_dict,
    load_packaged_lexicon,
)


class DetailRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.snapshot = load_packaged_lexicon()

    def test_active_entry_returns_emission_fragment(self) -> None:
        result = get_lexicon_entries(self.snapshot, ["ben-day_dots"])
        entry = result.entries[0]
        self.assertEqual(entry.emission_status, "emittable")
        self.assertIsInstance(entry.krea2_nl, str)
        self.assertTrue(entry.krea2_nl)

    def test_blocked_entry_suppresses_krea2_nl(self) -> None:
        result = get_lexicon_entries(self.snapshot, ["marker"])
        entry = result.entries[0]
        self.assertEqual(entry.emission_status, "not_emittable")
        self.assertIsNone(entry.krea2_nl)
        self.assertEqual(
            entry.related_emittable_ids, ("marker_(medium)",)
        )

    def test_unknown_ids_preserve_request_order(self) -> None:
        result = get_lexicon_entries(
            self.snapshot, ["missing_two", "halftone", "missing_one"]
        )
        self.assertEqual([entry.id for entry in result.entries], ["halftone"])
        self.assertEqual(
            result.unknown_ids, ("missing_two", "missing_one")
        )

    def test_relationships_preserve_factual_direction(self) -> None:
        result = get_lexicon_entries(
            self.snapshot, ["ben-day_dots", "halftone"]
        )
        self.assertEqual(
            [
                (
                    relationship.source_id,
                    relationship.target_id,
                    relationship.types,
                )
                for relationship in result.relationships
            ],
            [
                ("ben-day_dots", "halftone", ("opposes",)),
                ("halftone", "ben-day_dots", ("opposes",)),
            ],
        )

    def test_relationship_summary_only_connects_requested_ids(self) -> None:
        result = get_lexicon_entries(self.snapshot, ["ben-day_dots"])
        self.assertEqual(result.relationships, ())
        self.assertEqual(result.entries[0].opposes_ids, ("halftone",))

    def test_get_input_contract_is_strict(self) -> None:
        invalid_values = (
            [],
            ["id"] * 13,
            [""],
            ["halftone", "halftone"],
            "halftone",
        )
        for value in invalid_values:
            with self.subTest(value=value), self.assertRaises(
                RetrievalQueryError
            ):
                get_lexicon_entries(self.snapshot, value)  # type: ignore[arg-type]

    def test_serialized_blocked_entry_never_contains_emission_text(self) -> None:
        payload = get_result_to_dict(
            get_lexicon_entries(self.snapshot, ["marker"])
        )
        self.assertIsNone(payload["entries"][0]["krea2_nl"])


if __name__ == "__main__":
    unittest.main()
