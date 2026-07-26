from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from style_lexicon import (
    LexiconSearchIndex,
    RetrievalQueryError,
    load_lexicon,
    load_packaged_lexicon,
    meaningful_tokens,
    normalize_text,
    phrase_in_positive_context,
    positive_tokens,
)
from tests.test_loader import make_entry, write_fixture


class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.packaged = LexiconSearchIndex(load_packaged_lexicon())

    def test_normalization_is_nfkc_and_separator_stable(self) -> None:
        self.assertEqual(normalize_text(" ＮＯ_line-art!! "), "no line art")
        self.assertEqual(meaningful_tokens("soft style"), ())

    def test_fixed_negation_window_excludes_negative_evidence(self) -> None:
        text = "hard cel cuts, not soft painterly blending"
        self.assertFalse(phrase_in_positive_context("painterly blending", text))
        self.assertNotIn("painterly", positive_tokens(text))
        self.assertTrue(
            phrase_in_positive_context("not only watercolor", "not only watercolor")
        )

    def test_identifier_exact_has_highest_tier(self) -> None:
        result = self.packaged.search(["no_lineart"])
        self.assertEqual(result.candidates[0].id, "no_lineart")
        self.assertEqual(result.candidates[0].match_type, "identifier_exact")

    def test_identifier_tokens_are_not_treated_as_natural_negation(self) -> None:
        index = self._fixture_index(
            [make_entry("no_marks", krea2_nl="unrelated fragment")],
            core_ids=["no_marks"],
        )
        result = index.search(["clean marks"])
        self.assertEqual(result.candidates[0].id, "no_marks")
        self.assertEqual(result.candidates[0].match_type, "keyword")

    def test_literal_phrase_is_not_semantic_inference(self) -> None:
        result = self.packaged.search(["lineless rendering"])
        self.assertEqual([item.id for item in result.candidates], ["no_lineart"])
        self.assertEqual(result.candidates[0].match_type, "literal_phrase")

    def test_multiple_keyword_overlap_matches(self) -> None:
        result = self.packaged.search(["shapes defined by color and value"])
        candidate = result.candidates[0]
        self.assertEqual(candidate.id, "no_lineart")
        self.assertEqual(candidate.match_type, "keyword")
        self.assertEqual(
            set(candidate.matched_terms), {"shapes", "defined", "value"}
        )

    def test_separate_axes_do_not_form_an_artificial_phrase(self) -> None:
        index = self._fixture_index(
            [
                make_entry(
                    "axis_item",
                    axes=["shading", "color"],
                    krea2_nl="unrelated fragment",
                )
            ],
            core_ids=["axis_item"],
        )
        result = index.search(["shading color"])
        self.assertEqual(result.candidates[0].match_type, "keyword")

    def test_one_identifier_token_can_create_keyword_match(self) -> None:
        result = self.packaged.search(["soft watercolor"])
        self.assertEqual(result.candidates[0].id, "watercolor_(medium)")
        self.assertEqual(result.candidates[0].match_type, "keyword")
        self.assertEqual(result.candidates[0].matched_terms, ("watercolor",))

    def test_generic_single_word_is_unmatched(self) -> None:
        result = self.packaged.search(["soft"])
        self.assertEqual(result.candidates, ())
        self.assertEqual(result.unmatched_search_terms, ("soft",))

    def test_generic_identifier_token_does_not_create_false_candidate(self) -> None:
        result = self.packaged.search(["fisheye lens"])
        self.assertEqual(result.candidates, ())
        self.assertEqual(result.unmatched_search_terms, ("fisheye lens",))

    def test_negative_fragment_does_not_outrank_requested_concept(self) -> None:
        result = self.packaged.search(["soft painterly blending"])
        self.assertEqual(result.candidates[0].id, "painterly")
        self.assertNotEqual(result.candidates[0].id, "anime_coloring")

    def test_paraphrase_without_lexical_evidence_is_unmatched(self) -> None:
        result = self.packaged.search(["evanescent qzxv whisper"])
        self.assertEqual(result.candidates, ())
        self.assertEqual(
            result.unmatched_search_terms,
            ("evanescent qzxv whisper",),
        )

    def test_query_contract_is_strict(self) -> None:
        invalid_calls = (
            lambda: self.packaged.search([]),
            lambda: self.packaged.search(["x"] * 9),
            lambda: self.packaged.search([""]),
            lambda: self.packaged.search(["soft", "SOFT"]),
            lambda: self.packaged.search(["line", "color"], limit=1),
            lambda: self.packaged.search(["line"], limit=True),
            lambda: self.packaged.search(["line"], preferred_slots=["avoid"]),
            lambda: self.packaged.search(
                ["line"], preferred_axes=["not_an_axis"]
            ),
        )
        for call in invalid_calls:
            with self.subTest(call=call), self.assertRaises(
                RetrievalQueryError
            ):
                call()

    def test_match_tier_outranks_core_and_preferences(self) -> None:
        index = self._fixture_index(
            [
                make_entry(
                    "precise_term",
                    axes=["line"],
                    krea2_nl="unrelated fragment",
                ),
                make_entry(
                    "core",
                    slot="scene",
                    axes=["background"],
                    krea2_nl="precise term appears here",
                ),
            ],
            core_ids=["core"],
        )
        result = index.search(
            ["precise_term"],
            preferred_slots=["scene"],
            preferred_axes=["background"],
        )
        self.assertEqual(result.candidates[0].id, "precise_term")
        self.assertFalse(result.candidates[0].core)

    def test_core_is_only_a_final_tie_breaker(self) -> None:
        index = self._fixture_index(
            [
                make_entry("z_noncore", krea2_nl="brisk ink texture"),
                make_entry("a_core", krea2_nl="brisk ink texture"),
            ],
            core_ids=["a_core"],
        )
        result = index.search(["brisk ink"])
        self.assertEqual(result.candidates[0].id, "a_core")

    def test_slot_and_axis_preferences_only_reorder_equal_matches(self) -> None:
        index = self._fixture_index(
            [
                make_entry(
                    "style_item",
                    slot="style",
                    axes=["line"],
                    krea2_nl="brisk ink texture for contours",
                ),
                make_entry(
                    "scene_item",
                    slot="scene",
                    axes=["background"],
                    krea2_nl="brisk ink texture for backgrounds",
                ),
                make_entry(
                    "either_item",
                    slot="either",
                    axes=["background"],
                    krea2_nl="brisk ink texture for any region",
                ),
            ],
            core_ids=["style_item"],
        )
        result = index.search(
            ["brisk ink"],
            preferred_slots=["scene"],
            preferred_axes=["background"],
        )
        self.assertEqual(
            [item.id for item in result.candidates],
            ["scene_item", "either_item", "style_item"],
        )
        self.assertEqual(
            [item.preferred_slot_match for item in result.candidates],
            ["direct", "either_compatible", "none"],
        )

    def test_preferences_never_create_a_match(self) -> None:
        result = self.packaged.search(
            ["evanescent whisper"],
            preferred_slots=["style"],
            preferred_axes=["line"],
        )
        self.assertEqual(result.candidates, ())

    def test_each_matched_term_gets_a_representative(self) -> None:
        index = self._fixture_index(
            [
                make_entry("first", krea2_nl="amber hatch texture"),
                make_entry("second", krea2_nl="cobalt wash texture"),
                make_entry("extra", krea2_nl="amber hatch accent"),
            ],
            core_ids=["extra"],
        )
        result = index.search(
            ["amber hatch", "cobalt wash"],
            limit=2,
        )
        self.assertIn("second", {item.id for item in result.candidates})
        self.assertTrue(
            {"first", "extra"} & {item.id for item in result.candidates}
        )
        self.assertEqual(len(result.search_term_coverage), 2)

    def test_same_candidate_merges_multiple_search_terms(self) -> None:
        result = self.packaged.search(
            ["lineless rendering", "shapes defined by color and value"]
        )
        candidate = next(
            item for item in result.candidates if item.id == "no_lineart"
        )
        self.assertEqual(
            candidate.matched_search_terms,
            (
                "lineless rendering",
                "shapes defined by color and value",
            ),
        )

    def test_identical_normalized_nl_uses_one_representative(self) -> None:
        index = self._fixture_index(
            [
                make_entry("alpha", krea2_nl="brisk ink texture"),
                make_entry("beta", krea2_nl="BRISK  ink-texture"),
            ],
            core_ids=["beta"],
        )
        result = index.search(["brisk ink"])
        self.assertEqual([item.id for item in result.candidates], ["beta"])

    def test_direct_blocked_match_is_separate(self) -> None:
        result = self.packaged.search(["cel_shading"])
        self.assertNotIn(
            "cel_shading", {item.id for item in result.candidates}
        )
        blocked = result.blocked_matches[0]
        self.assertEqual(blocked.id, "cel_shading")
        self.assertEqual(blocked.status, "not_emittable")
        self.assertEqual(
            blocked.related_emittable_ids,
            ("anime_coloring", "cel_rendering"),
        )

    def test_approximate_blocked_match_is_not_reported(self) -> None:
        result = self.packaged.search(["cel shading treatment"])
        self.assertEqual(result.blocked_matches, ())

    def test_asymmetric_opposes_is_normalized(self) -> None:
        index = self._fixture_index(
            [
                make_entry(
                    "alpha",
                    krea2_nl="alpha texture",
                    opposes_ids=["beta"],
                ),
                make_entry("beta", krea2_nl="beta texture"),
            ],
            core_ids=["alpha"],
        )
        result = index.search(["alpha", "beta"], limit=2)
        self.assertEqual(result.contrast_signals[0].ids, ("alpha", "beta"))
        self.assertEqual(
            result.contrast_signals[0].relationship_types, ("opposes",)
        )

    def test_related_and_opposes_overlap_preserves_both_types(self) -> None:
        result = self.packaged.search(
            ["anime_coloring", "flat_color"], limit=2
        )
        self.assertEqual(len(result.contrast_signals), 1)
        self.assertEqual(
            result.contrast_signals[0].relationship_types,
            ("opposes", "related"),
        )

    def test_results_are_repeatable(self) -> None:
        arguments = {
            "search_terms": ["soft watercolor", "lineless rendering"],
            "preferred_slots": ["style"],
            "preferred_axes": ["medium", "line"],
        }
        first = self.packaged.search(**arguments)
        for _ in range(5):
            self.assertEqual(self.packaged.search(**arguments), first)

    @staticmethod
    def _fixture_index(
        entries: list[dict[str, object]],
        *,
        core_ids: list[str],
    ) -> LexiconSearchIndex:
        temp_dir = tempfile.TemporaryDirectory()
        RetrievalTests.addClassCleanup(temp_dir.cleanup)
        root = Path(temp_dir.name)
        write_fixture(root, entries, core_ids=core_ids)
        return LexiconSearchIndex(load_lexicon(root))


if __name__ == "__main__":
    unittest.main()
