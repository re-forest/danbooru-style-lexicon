from __future__ import annotations

import importlib
import importlib.util
import json
import sys
import tempfile
import types
import unittest
import warnings
import zipfile
from pathlib import Path
from typing import Any

from scripts.release_support import (
    MANIFEST_NAME,
    PLUGIN_SLUG,
    RUNTIME_FILES,
    ReleaseValidationError,
    archive_sha256,
    build_release,
    verify_release,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class FakePluginContext:
    def __init__(self) -> None:
        self.tools: list[dict[str, Any]] = []
        self.skills: list[dict[str, Any]] = []

    def register_tool(self, **kwargs: Any) -> None:
        self.tools.append(kwargs)

    def register_skill(
        self, name: str, path: Path, description: str = ""
    ) -> None:
        self.skills.append(
            {"name": name, "path": path, "description": description}
        )


class PackagingTests(unittest.TestCase):
    def test_release_is_reproducible_and_allow_listed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            first = Path(temp) / "first.zip"
            second = Path(temp) / "second.zip"
            build_release(REPO_ROOT, first)
            build_release(REPO_ROOT, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(archive_sha256(first), archive_sha256(second))
            manifest = verify_release(first)
            self.assertEqual(set(manifest["files"]), set(RUNTIME_FILES))
            self.assertNotIn(
                "data/lexicon/entries_summary.csv", manifest["files"]
            )
            self.assertEqual(
                manifest["skill_source"],
                "skills/expand-krea2-style/SKILL.md",
            )

    def test_release_contains_no_absolute_or_parent_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            archive_path = Path(temp) / "release.zip"
            build_release(REPO_ROOT, archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                for name in archive.namelist():
                    self.assertTrue(name.startswith(f"{PLUGIN_SLUG}/"))
                    self.assertNotIn("\\", name)
                    self.assertNotIn("..", Path(name).parts)
                    self.assertNotIn(str(REPO_ROOT), name)

    def test_tampered_release_fails_verification(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            archive_path = Path(temp) / "release.zip"
            build_release(REPO_ROOT, archive_path)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with zipfile.ZipFile(
                    archive_path, "a", compression=zipfile.ZIP_DEFLATED
                ) as archive:
                    archive.writestr(
                        f"{PLUGIN_SLUG}/plugin.yaml", b"name: tampered\n"
                    )
            with self.assertRaises(ReleaseValidationError):
                verify_release(archive_path)

    def test_clean_extraction_registers_tools_and_single_skill_source(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_root = Path(temp)
            archive_path = temp_root / "release.zip"
            build_release(REPO_ROOT, archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                archive.extractall(temp_root / "install")
            plugin_dir = temp_root / "install" / PLUGIN_SLUG

            module = self._load_extracted_plugin(plugin_dir, "clean")
            context = FakePluginContext()
            module.register(context)

            self.assertEqual(
                {tool["name"] for tool in context.tools},
                {"style_lexicon_search", "style_lexicon_get"},
            )
            self.assertEqual(len(context.skills), 1)
            bundled_skill = context.skills[0]["path"].resolve()
            external_skill = (
                plugin_dir
                / "skills"
                / "expand-krea2-style"
                / "SKILL.md"
            ).resolve()
            self.assertEqual(bundled_skill, external_skill)
            plugin_root = plugin_dir.resolve()
            self.assertTrue(str(bundled_skill).startswith(str(plugin_root)))

            search = next(
                tool for tool in context.tools
                if tool["name"] == "style_lexicon_search"
            )
            payload = json.loads(
                search["handler"]({"search_terms": ["halftone"]})
            )
            self.assertIn(
                "halftone",
                {candidate["id"] for candidate in payload["candidates"]},
            )
            owner = search["handler"].__self__
            self.assertTrue(
                str(owner.snapshot.source_dir).startswith(str(plugin_root))
            )
            self.assertNotIn(str(REPO_ROOT), str(owner.snapshot.source_dir))

    def test_snapshot_changes_require_new_registration(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_root = Path(temp)
            archive_path = temp_root / "release.zip"
            build_release(REPO_ROOT, archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                archive.extractall(temp_root / "install")
            plugin_dir = temp_root / "install" / PLUGIN_SLUG
            module = self._load_extracted_plugin(plugin_dir, "refresh")

            before = FakePluginContext()
            module.register(before)
            old_owner = before.tools[0]["handler"].__self__
            old_checkpoint = old_owner.snapshot.metadata.checkpoint

            metadata_path = (
                plugin_dir / "data" / "lexicon" / "entries.meta.json"
            )
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["checkpoint"] = f"{old_checkpoint}-restart-test"
            metadata_path.write_text(
                json.dumps(metadata, ensure_ascii=False),
                encoding="utf-8",
            )
            self.assertEqual(
                old_owner.snapshot.metadata.checkpoint, old_checkpoint
            )

            after = FakePluginContext()
            module.register(after)
            new_checkpoint = (
                after.tools[0]["handler"].__self__.snapshot.metadata.checkpoint
            )
            self.assertEqual(
                new_checkpoint, f"{old_checkpoint}-restart-test"
            )

    def test_corrupt_snapshot_registers_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_root = Path(temp)
            archive_path = temp_root / "release.zip"
            build_release(REPO_ROOT, archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                archive.extractall(temp_root / "install")
            plugin_dir = temp_root / "install" / PLUGIN_SLUG
            entries_path = (
                plugin_dir / "data" / "lexicon" / "entries.jsonl"
            )
            entries_path.write_text("{invalid", encoding="utf-8")

            module = self._load_extracted_plugin(plugin_dir, "failure")
            context = FakePluginContext()
            with self.assertRaisesRegex(RuntimeError, "Plugin disabled"):
                module.register(context)
            self.assertEqual(context.tools, [])
            self.assertEqual(context.skills, [])

    def test_install_instructions_use_same_skill_source(self) -> None:
        text = (REPO_ROOT / "INSTALL.md").read_text(encoding="utf-8")
        self.assertIn("skills.external_dirs", text)
        self.assertIn(
            "~/.hermes/plugins/danbooru-style-lexicon/skills", text
        )
        self.assertIn("not a second copy", text)

    def _load_extracted_plugin(
        self, plugin_dir: Path, suffix: str
    ) -> Any:
        namespace_name = f"hermes_plugins.package_test_{suffix}"
        if "hermes_plugins" not in sys.modules:
            namespace = types.ModuleType("hermes_plugins")
            namespace.__path__ = []  # type: ignore[attr-defined]
            namespace.__package__ = "hermes_plugins"
            sys.modules["hermes_plugins"] = namespace
        spec = importlib.util.spec_from_file_location(
            namespace_name,
            plugin_dir / "__init__.py",
            submodule_search_locations=[str(plugin_dir)],
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("could not create extracted Plugin spec")
        module = importlib.util.module_from_spec(spec)
        module.__package__ = namespace_name
        module.__path__ = [str(plugin_dir)]
        sys.modules[namespace_name] = module
        spec.loader.exec_module(module)
        importlib.import_module(f"{namespace_name}.hermes_plugin")
        return module


if __name__ == "__main__":
    unittest.main()
