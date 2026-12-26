from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

SCRIPT_DIRECTORY = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPT_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIRECTORY))
import runtime_service as runtime  # noqa: E402

STATE = {
    "migrations": "current",
    "runtimeId": "this-runtime",
    "configurationId": "settings-one",
    "ocrProvider": "paddleocr_vl_api",
    "regionDetectionProvider": "manual",
    "capabilities": {
        "imageIntake": "ready",
        "pdf": "requires_agent_renderer",
        "word": "requires_agent_renderer",
    },
}
HEALTH = {
    "status": "ok",
    "database": "ok",
    "runtimeId": "this-runtime",
    "configurationId": "settings-one",
    "ocrProvider": "paddleocr_vl_api",
    "regionDetectionProvider": "manual",
}


class RuntimeServiceTests(unittest.TestCase):
    def test_stale_config_requires_restart_without_launching_or_migrating(self):
        for change in (
            {"regionDetectionProvider": "yescan"},
            {"ocrProvider": "paddleocr"},
            {"configurationId": "settings-two"},
            {"configurationId": None},
        ):
            with (
                self.subTest(change=change),
                patch.object(runtime, "_probe", return_value=STATE),
                patch.object(runtime, "_health", return_value={**HEALTH, **change}),
                patch.object(runtime, "_command") as command,
                patch.object(runtime.subprocess, "Popen") as spawn,
            ):
                for action in (runtime.check, runtime.prepare):
                    with self.assertRaises(runtime.RuntimeServiceError) as error:
                        action(Path.cwd())
                    self.assertEqual(error.exception.code, "runtime_configuration_changed")
                    self.assertEqual(error.exception.action, "restart_runtime")
                command.assert_not_called()
                spawn.assert_not_called()

    def test_check_rejects_pending_migration_without_starting_or_writing(self):
        with (
            patch.object(runtime, "_probe", return_value={**STATE, "migrations": "pending"}),
            patch.object(runtime.subprocess, "Popen") as spawn,
        ):
            with self.assertRaises(runtime.RuntimeServiceError) as captured:
                runtime.check(Path.cwd())
            self.assertEqual(captured.exception.code, "database_migration_pending")
            spawn.assert_not_called()

    def test_healthy_existing_runtime_is_reused_without_migration(self):
        with (
            patch.object(runtime, "_probe", return_value=STATE),
            patch.object(runtime, "_health", return_value=HEALTH),
            patch.object(runtime, "_command") as command,
            patch.object(runtime.subprocess, "Popen") as spawn,
        ):
            self.assertEqual(runtime.prepare(Path.cwd())["status"], "ready")
            command.assert_not_called()
            spawn.assert_not_called()

    def test_another_service_is_never_stopped_or_migrated(self):
        for start_api in (True, False):
            occupied = Mock()
            with (
                self.subTest(start_api=start_api),
                patch.object(runtime, "_probe", return_value=STATE),
                patch.object(runtime, "_health", return_value={**HEALTH, "runtimeId": "other"}),
                patch.object(runtime.socket, "create_connection", return_value=occupied),
                patch.object(runtime, "_command") as command,
                patch.object(runtime.subprocess, "Popen") as spawn,
            ):
                with self.assertRaises(runtime.RuntimeServiceError) as captured:
                    runtime.prepare(Path.cwd(), start_api=start_api)
                self.assertEqual(captured.exception.code, "runtime_port_in_use")
                command.assert_not_called()
                spawn.assert_not_called()
                occupied.close.assert_called_once()

    def test_prepare_migrates_then_starts_and_probes_only_its_own_runtime(self):
        process = Mock()
        process.poll.return_value = None
        with (
            patch.object(
                runtime, "_probe", side_effect=[{**STATE, "migrations": "pending"}, STATE, STATE]
            ),
            patch.object(runtime, "_health", side_effect=[None, HEALTH, HEALTH]),
            patch.object(runtime.socket, "create_connection", side_effect=OSError),
            patch.object(runtime, "_command", return_value=Mock(returncode=0)) as command,
            patch.object(runtime, "_python", return_value=Path(sys.executable)),
            patch.object(runtime.subprocess, "Popen", return_value=process) as spawn,
        ):
            self.assertEqual(runtime.prepare(Path.cwd())["status"], "ready")
            self.assertEqual(command.call_args.args[1], ["-m", "alembic", "upgrade", "head"])
            self.assertIn("127.0.0.1", spawn.call_args.args[0])
            process.terminate.assert_not_called()

    def test_database_only_preparation_migrates_without_starting_a_service(self):
        with (
            patch.object(
                runtime, "_probe", side_effect=[{**STATE, "migrations": "pending"}, STATE]
            ),
            patch.object(runtime, "_health", return_value=None),
            patch.object(runtime.socket, "create_connection", side_effect=OSError),
            patch.object(runtime, "_command", return_value=Mock(returncode=0)) as command,
            patch.object(runtime.subprocess, "Popen") as spawn,
        ):
            result = runtime.prepare(Path.cwd(), start_api=False)
            self.assertEqual(result["status"], "prepared")
            self.assertEqual(result["database"], "current")
            self.assertEqual(result["api"], "not_started")
            command.assert_called_once()
            spawn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
