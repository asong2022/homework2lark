from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = SKILL_ROOT / "scripts" / "doctor.py"
SPEC = importlib.util.spec_from_file_location("homework_skill_doctor", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Unable to load doctor module")
doctor = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = doctor
SPEC.loader.exec_module(doctor)


def _install_skill(root: Path, name: str) -> None:
    target = root / name
    target.mkdir(parents=True)
    (target / "SKILL.md").write_text(f"---\nname: {name}\n---\n", encoding="utf-8")


class BundleManifestTests(unittest.TestCase):
    def test_skill_frontmatter_uses_only_standard_top_level_keys(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = skill.split("---", 2)[1]
        top_level_keys = {
            line.split(":", 1)[0]
            for line in frontmatter.splitlines()
            if line and not line[0].isspace()
        }

        self.assertLessEqual(
            top_level_keys,
            {
                "name",
                "description",
                "license",
                "allowed-tools",
                "metadata",
                "compatibility",
            },
        )
        self.assertNotIn("version", top_level_keys)
        self.assertIn(f'version: "{doctor.load_bundle(SKILL_ROOT)["version"]}"', frontmatter)

    def test_bundle_declares_one_entry_and_five_stages(self) -> None:
        manifest = doctor.load_bundle(SKILL_ROOT)

        self.assertEqual(manifest["entrySkill"], "shi-homework2lark")
        self.assertEqual(
            [stage["id"] for stage in manifest["stages"]],
            ["intake", "mistakes", "variants", "practice", "feedback"],
        )
        for required_file in manifest["resources"]["requiredFiles"]:
            self.assertTrue((SKILL_ROOT / required_file).is_file(), required_file)

    def test_router_contains_all_handoffs_and_external_delegation(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        handoffs = (SKILL_ROOT / "references" / "orchestration-and-handoffs.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("唯一入口", skill)
        self.assertIn("禁止 AI 自动判断", skill)
        self.assertIn("lark-base", skill)
        self.assertIn("shi-ocr", skill)
        self.assertIn("wumu-jihe-html", skill)
        self.assertIn("quark-wrongbook.md", skill)
        self.assertIn("collect-new", skill)
        for block in (
            "task",
            "source",
            "questions",
            "mistakes",
            "base",
            "variants",
            "practice",
            "feedback",
        ):
            self.assertIn(f"[homework/{block}]", handoffs)
        self.assertTrue((SKILL_ROOT / "scripts" / "workflow.py").is_file())
        self.assertTrue((SKILL_ROOT / "scripts" / "retry_batch.py").is_file())
        self.assertTrue((SKILL_ROOT / "scripts" / "quark_wrongbook.py").is_file())

    def test_release_contains_batch_table_and_image_scale_contracts(self) -> None:
        manifest = doctor.load_bundle(SKILL_ROOT)
        required_files = set(manifest["resources"]["requiredFiles"])
        self.assertIn("scripts/intake_batch.py", required_files)
        self.assertIn("scripts/runtime_service.py", required_files)
        self.assertIn("scripts/retry_evidence.py", required_files)
        self.assertIn("references/batch-intake.md", required_files)
        self.assertIn("references/question-asset-contract.md", required_files)
        self.assertIn("references/practice-sheet-template.md", required_files)

        question_contract = (SKILL_ROOT / "references" / "question-asset-contract.md").read_text(
            encoding="utf-8"
        )
        practice_contract = (SKILL_ROOT / "references" / "practice-sheet-template.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("____", question_contract)
        self.assertIn("[?]", question_contract)
        self.assertIn("imageScalePercent", practice_contract)

        evals = json.loads((SKILL_ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))
        eval_ids = {item["id"] for item in evals["evals"]}
        self.assertTrue({4, 31, 32, 33, 34, 35, 36, 37, 38}.issubset(eval_ids))

    def test_published_skill_has_no_removed_web_entrypoint(self) -> None:
        forbidden = ("--web-url", "mode web", "npm run dev:web", "Web intake")
        paths = [SKILL_ROOT / "SKILL.md", SKILL_ROOT / "evals" / "evals.json"]
        paths.extend((SKILL_ROOT / "references").glob("*.md"))
        for path in paths:
            text = path.read_text(encoding="utf-8")
            for phrase in forbidden:
                self.assertNotIn(phrase, text, f"{phrase!r} remains in {path.name}")


class DoctorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = doctor.load_bundle(SKILL_ROOT)

    def test_ready_when_required_and_recommended_dependencies_exist(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for name in (
                "lark-base",
                "shi-shared",
                "shi-ocr",
                "shi-mineru",
                "shi-paddleocr",
                "shi-kescan",
                "wumu-jihe-html",
            ):
                _install_skill(root, name)

            report = doctor.build_report(
                SKILL_ROOT,
                manifest=self.manifest,
                skill_roots=[root],
                command_available=lambda _name: True,
                module_available=lambda _name: True,
            )

        self.assertEqual(report["overallStatus"], "ready")
        self.assertTrue(all(stage["status"] == "ready" for stage in report["stages"]))
        self.assertEqual(report["privacy"]["networkCalls"], 0)

    def test_missing_recommended_ocr_degrades_without_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            _install_skill(root, "lark-base")

            report = doctor.build_report(
                SKILL_ROOT,
                manifest=self.manifest,
                skill_roots=[root],
                command_available=lambda _name: True,
                module_available=lambda _name: True,
            )

        self.assertEqual(report["overallStatus"], "degraded")
        intake = next(stage for stage in report["stages"] if stage["id"] == "intake")
        self.assertEqual(intake["status"], "degraded")
        self.assertIn("skill:shi-ocr", intake["missingRecommended"])

    def test_missing_filesystem_base_degrades_because_cli_embedded_guide_remains(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            report = doctor.build_report(
                SKILL_ROOT,
                manifest=self.manifest,
                skill_roots=[Path(temp_dir)],
                command_available=lambda _name: True,
                module_available=lambda _name: True,
            )

        self.assertEqual(report["overallStatus"], "degraded")
        base_check = next(item for item in report["skills"] if item["name"] == "lark-base")
        self.assertFalse(base_check["available"])
        mistakes = next(stage for stage in report["stages"] if stage["id"] == "mistakes")
        self.assertIn("skill:lark-base", mistakes["missingRecommended"])

    def test_report_does_not_expose_discovered_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            _install_skill(root, "lark-base")
            report = doctor.build_report(
                SKILL_ROOT,
                manifest=self.manifest,
                skill_roots=[root],
                command_available=lambda _name: True,
                module_available=lambda _name: True,
            )

            serialized = json.dumps(report, ensure_ascii=False)

        self.assertNotIn(str(root), serialized)
        self.assertNotIn(str(Path.home()), serialized)
        self.assertEqual(report["privacy"]["filesystemPathsReported"], 0)


if __name__ == "__main__":
    unittest.main()
