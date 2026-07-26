from __future__ import annotations

import importlib.util
import importlib
import json
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_PACKAGE_NAME = "hermes_plugins.test_style_lexicon"


def _load_like_hermes() -> Any:
    if "hermes_plugins" not in sys.modules:
        namespace = types.ModuleType("hermes_plugins")
        namespace.__path__ = []  # type: ignore[attr-defined]
        namespace.__package__ = "hermes_plugins"
        sys.modules["hermes_plugins"] = namespace
    spec = importlib.util.spec_from_file_location(
        PLUGIN_PACKAGE_NAME,
        REPO_ROOT / "__init__.py",
        submodule_search_locations=[str(REPO_ROOT)],
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("could not create Hermes-style Plugin spec")
    module = importlib.util.module_from_spec(spec)
    module.__package__ = PLUGIN_PACKAGE_NAME
    module.__path__ = [str(REPO_ROOT)]
    sys.modules[PLUGIN_PACKAGE_NAME] = module
    spec.loader.exec_module(module)
    return module


PLUGIN_MODULE = _load_like_hermes()
REGISTRATION_MODULE = importlib.import_module(
    f"{PLUGIN_PACKAGE_NAME}.hermes_plugin"
)
SCHEMAS_MODULE = importlib.import_module(
    f"{PLUGIN_PACKAGE_NAME}.hermes_plugin.schemas"
)
register_from_directory = REGISTRATION_MODULE.register_from_directory
GET_SCHEMA = SCHEMAS_MODULE.GET_SCHEMA
GET_TOOL_NAME = SCHEMAS_MODULE.GET_TOOL_NAME
SEARCH_SCHEMA = SCHEMAS_MODULE.SEARCH_SCHEMA
SEARCH_TOOL_NAME = SCHEMAS_MODULE.SEARCH_TOOL_NAME
TOOLSET_NAME = SCHEMAS_MODULE.TOOLSET_NAME


class FakePluginContext:
    def __init__(self) -> None:
        self.registrations: list[dict[str, Any]] = []
        self.skill_registrations: list[dict[str, Any]] = []

    def register_tool(self, **kwargs: Any) -> None:
        self.registrations.append(kwargs)

    def register_skill(
        self, name: str, path: Path, description: str = ""
    ) -> None:
        self.skill_registrations.append(
            {
                "name": name,
                "path": path,
                "description": description,
            }
        )


class PluginContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.context = FakePluginContext()
        register_from_directory(self.context, REPO_ROOT)
        self.by_name = {
            registration["name"]: registration
            for registration in self.context.registrations
        }

    def test_manifest_declares_both_tools(self) -> None:
        manifest = (REPO_ROOT / "plugin.yaml").read_text(encoding="utf-8")
        self.assertIn("name: danbooru-style-lexicon", manifest)
        self.assertIn(f"- {SEARCH_TOOL_NAME}", manifest)
        self.assertIn(f"- {GET_TOOL_NAME}", manifest)

    def test_registration_exposes_exactly_two_tools_in_one_toolset(self) -> None:
        self.assertEqual(set(self.by_name), {SEARCH_TOOL_NAME, GET_TOOL_NAME})
        self.assertEqual(
            {
                registration["toolset"]
                for registration in self.context.registrations
            },
            {TOOLSET_NAME},
        )
        self.assertTrue(
            all(
                callable(registration["handler"])
                for registration in self.context.registrations
            )
        )

    def test_registration_exposes_namespaced_skill_source(self) -> None:
        self.assertEqual(len(self.context.skill_registrations), 1)
        registration = self.context.skill_registrations[0]
        self.assertEqual(registration["name"], "expand-krea2-style")
        self.assertEqual(registration["path"].name, "SKILL.md")
        self.assertTrue(registration["path"].is_file())

    def test_tool_descriptions_point_to_bundled_skill(self) -> None:
        qualified = "danbooru-style-lexicon:expand-krea2-style"
        self.assertIn(qualified, SEARCH_SCHEMA["description"])
        self.assertIn(qualified, GET_SCHEMA["description"])

    def test_schemas_are_closed_and_match_registered_names(self) -> None:
        self.assertEqual(SEARCH_SCHEMA["name"], SEARCH_TOOL_NAME)
        self.assertEqual(GET_SCHEMA["name"], GET_TOOL_NAME)
        for schema in (SEARCH_SCHEMA, GET_SCHEMA):
            parameters = schema["parameters"]
            self.assertEqual(parameters["type"], "object")
            self.assertFalse(parameters["additionalProperties"])

    def test_search_schema_keeps_preferences_soft_and_optional(self) -> None:
        parameters = SEARCH_SCHEMA["parameters"]
        self.assertEqual(parameters["required"], ["search_terms"])
        self.assertNotIn("preferred_slots", parameters["required"])
        self.assertNotIn("preferred_axes", parameters["required"])
        self.assertEqual(
            parameters["properties"]["limit"]["default"], 8
        )

    def test_search_handler_returns_compact_json_contract(self) -> None:
        payload = self._call(
            SEARCH_TOOL_NAME,
            {
                "search_terms": [
                    "lineless rendering",
                    "shapes defined by color and value",
                ],
                "preferred_slots": ["style"],
                "preferred_axes": ["line"],
                "limit": 8,
            },
        )
        candidate = next(
            item
            for item in payload["candidates"]
            if item["id"] == "no_lineart"
        )
        self.assertEqual(
            candidate["matched_search_terms"],
            [
                "lineless rendering",
                "shapes defined by color and value",
            ],
        )
        self.assertEqual(candidate["preferred_slot_match"], "direct")
        self.assertNotIn("definition_short", candidate)
        self.assertNotIn("danbooru_text", candidate)
        self.assertNotIn("related_ids", candidate)

    def test_search_handler_separates_blocked_matches(self) -> None:
        payload = self._call(
            SEARCH_TOOL_NAME, {"search_terms": ["cel_shading"]}
        )
        self.assertNotIn(
            "cel_shading",
            {candidate["id"] for candidate in payload["candidates"]},
        )
        self.assertEqual(payload["blocked_matches"][0]["id"], "cel_shading")

    def test_get_handler_returns_active_blocked_and_unknown(self) -> None:
        payload = self._call(
            GET_TOOL_NAME,
            {"ids": ["halftone", "marker", "missing"]},
        )
        by_id = {entry["id"]: entry for entry in payload["entries"]}
        self.assertIsInstance(by_id["halftone"]["krea2_nl"], str)
        self.assertIsNone(by_id["marker"]["krea2_nl"])
        self.assertEqual(payload["unknown_ids"], ["missing"])

    def test_get_handler_returns_directional_relationships(self) -> None:
        payload = self._call(
            GET_TOOL_NAME,
            {"ids": ["ben-day_dots", "halftone"]},
        )
        self.assertEqual(
            payload["relationships"],
            [
                {
                    "source_id": "ben-day_dots",
                    "target_id": "halftone",
                    "types": ["opposes"],
                },
                {
                    "source_id": "halftone",
                    "target_id": "ben-day_dots",
                    "types": ["opposes"],
                },
            ],
        )

    def test_invalid_handler_inputs_return_structured_json_errors(self) -> None:
        cases = (
            (SEARCH_TOOL_NAME, {}),
            (
                SEARCH_TOOL_NAME,
                {"search_terms": ["one", "two"], "limit": 1},
            ),
            (
                SEARCH_TOOL_NAME,
                {"search_terms": ["line"], "unknown": True},
            ),
            (GET_TOOL_NAME, {"ids": "halftone"}),
        )
        for tool_name, params in cases:
            with self.subTest(tool=tool_name, params=params):
                payload = self._call(tool_name, params)
                self.assertFalse(payload["success"])
                self.assertEqual(
                    payload["error"]["code"], "invalid_request"
                )

    def test_startup_validation_failure_registers_no_tools(self) -> None:
        context = FakePluginContext()
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(
                RuntimeError, "Plugin disabled"
            ):
                register_from_directory(context, Path(temp_dir))
        self.assertEqual(context.registrations, [])
        self.assertEqual(context.skill_registrations, [])

    def test_missing_skill_registers_nothing(self) -> None:
        context = FakePluginContext()
        with tempfile.TemporaryDirectory() as temp_dir:
            plugin_dir = Path(temp_dir)
            shutil.copytree(REPO_ROOT / "data", plugin_dir / "data")
            with self.assertRaisesRegex(RuntimeError, "Skill is missing"):
                register_from_directory(context, plugin_dir)
        self.assertEqual(context.registrations, [])
        self.assertEqual(context.skill_registrations, [])

    def test_repository_root_shim_matches_hermes_discovery_shape(self) -> None:
        self.assertEqual(
            PLUGIN_MODULE.__package__, PLUGIN_PACKAGE_NAME
        )
        context = FakePluginContext()
        PLUGIN_MODULE.register(context)
        self.assertEqual(len(context.registrations), 2)
        self.assertEqual(len(context.skill_registrations), 1)
        handler_owner = context.registrations[0]["handler"].__self__
        self.assertTrue(
            handler_owner.snapshot.__class__.__module__.startswith(
                PLUGIN_PACKAGE_NAME
            )
        )

    def _call(
        self, tool_name: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        result = self.by_name[tool_name]["handler"](params)
        self.assertIsInstance(result, str)
        return json.loads(result)


if __name__ == "__main__":
    unittest.main()
