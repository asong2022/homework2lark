from __future__ import annotations

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
from tests.conftest import image_bytes


def test_fresh_local_runtime_prepares_and_accepts_vision_intake_without_ocr_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[4]
    helper = root / ".agents" / "skills" / "shi-homework2lark" / "scripts" / "runtime_service.py"
    spec = importlib.util.spec_from_file_location("runtime_bootstrap_test", helper)
    assert spec is not None and spec.loader is not None
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    database = tmp_path / "new" / "nested" / "isolated-first-use.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database.as_posix()}")
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    monkeypatch.setenv("PADDLEOCR_ACCESS_TOKEN", "")
    monkeypatch.setenv("OCR_PROVIDER", "paddleocr_vl_api")
    monkeypatch.setenv("REGION_DETECTION_PROVIDER", "manual")
    with socket.socket() as binding:
        binding.bind(("127.0.0.1", 0))
        port = binding.getsockname()[1]

    # Read-only checking must not create even an empty database or launch a service.
    with pytest.raises(runtime.RuntimeServiceError, match="数据库需要升级"):
        runtime.check(root, port=port)
    assert not database.exists()
    assert not database.parent.exists()

    children: list[subprocess.Popen[bytes]] = []
    original_popen = subprocess.Popen

    def launch(*args: object, **kwargs: object) -> subprocess.Popen[bytes]:
        child = original_popen(*args, **kwargs)
        if args and isinstance(args[0], list) and "uvicorn" in args[0]:
            children.append(child)
        return child

    try:
        with patch.object(runtime.subprocess, "Popen", side_effect=launch):
            database_only = runtime.prepare(root, port=port, start_api=False)
            assert database_only["status"] == "prepared"
            assert database_only["database"] == "current"
            assert database_only["api"] == "not_started"
            assert database.is_file()
            assert children == []
            prepared = runtime.prepare(root, port=port)
            assert prepared["status"] == "ready"
            assert runtime.prepare(root, port=port)["status"] == "ready"
        assert len(children) == 1
        endpoint = f"http://127.0.0.1:{port}/api/v1"
        source = requests.post(
            f"{endpoint}/assets",
            files={"file": ("synthetic.png", image_bytes(), "image/png")},
            timeout=10,
        )
        assert source.status_code == 201, source.text
        region = requests.post(
            f"{endpoint}/assets/{source.json()['assetId']}/regions",
            json={
                "coordinateSystem": "normalized_top_left",
                "bbox": {"x": 0, "y": 0, "width": 1, "height": 1},
            },
            timeout=10,
        ).json()
        revision = requests.post(
            f"{endpoint}/regions/{region['regionId']}/revisions",
            json={
                "recognitionSource": "ai_vision",
                "correctedText": "3个苹果加2个苹果，共几个苹果？",
            },
            timeout=10,
        )
        assert revision.status_code == 201, revision.text
        record = requests.get(f"{endpoint}/problems/{region['problemId']}", timeout=10).json()
        assert record["humanRevision"]["recognitionSource"] == "ai_vision"
        assert record["history"]["ocrRuns"] == []
        # No publication: this test never accesses the user's Base or a cloud OCR.
        assert record["publication"] is None
        assert prepared["capabilities"]["ocr"] == "optional_unconfigured"
        initial = requests.get(f"{endpoint}/health", timeout=5).json()
        assert initial["regionDetectionReady"] is False
        assert initial["regionDetectionProvider"] == "manual"
        # A changed configuration must not silently reuse the old listener, even if
        # repository and database are identical. No external service is contacted.
        monkeypatch.setenv("REGION_DETECTION_PROVIDER", "yescan")
        for action in (runtime.prepare, runtime.check):
            with pytest.raises(runtime.RuntimeServiceError) as stale:
                action(root, port=port)
            assert stale.value.code == "runtime_configuration_changed"
            assert stale.value.action == "restart_runtime"
        monkeypatch.setenv("REGION_DETECTION_PROVIDER", "manual")
        monkeypatch.setenv("PADDLEOCR_ACCESS_TOKEN", "local-test-credential")
        with pytest.raises(runtime.RuntimeServiceError) as stale:
            runtime.check(root, port=port)
        assert stale.value.code == "runtime_configuration_changed"
        assert "local-test-credential" not in str(stale.value)
        monkeypatch.setenv("PADDLEOCR_ACCESS_TOKEN", "")
        assert runtime.check(root, port=port)["status"] == "ready"
        assert requests.get(f"{endpoint}/health", timeout=5).json() == initial
        assert children[0].poll() is None
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
            child.wait(timeout=10)


@pytest.mark.skipif(os.name != "nt", reason="Windows launcher integration")
def test_windows_prepare_preserves_config_and_does_not_start_an_api(tmp_path: Path) -> None:
    powershell = shutil.which("powershell.exe")
    assert powershell is not None
    with socket.socket() as binding:
        try:
            binding.bind(("127.0.0.1", 8000))
        except OSError:
            pytest.skip("fixed launcher port is already owned by another local service")

    source = Path(__file__).resolve().parents[4]
    checkout = tmp_path / "isolated repo 证据"
    for relative in (
        ".env.example",
        "apps/api/pyproject.toml",
        "apps/api/uv.lock",
        "apps/api/alembic.ini",
        "scripts/start-local.ps1",
        ".agents/skills/shi-homework2lark/scripts/runtime_service.py",
    ):
        destination = checkout / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, destination)
    for relative in ("apps/api/src", "apps/api/alembic"):
        shutil.copytree(
            source / relative, checkout / relative, ignore=shutil.ignore_patterns("__pycache__")
        )
    configuration = checkout / ".env"
    configuration.write_text("APP_ENV=test\nTEACHER_SETTING=preserve\n", encoding="utf-8")
    original_config = configuration.read_bytes()
    database = checkout / "data" / "launcher.db"
    environment = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{database.as_posix()}",
        "STORAGE_ROOT": str(checkout / "storage"),
        "PADDLEOCR_ACCESS_TOKEN": "",
        "UV_NATIVE_TLS": "true",
        "UV_PYTHON": sys.executable,
    }
    environment.pop("VIRTUAL_ENV", None)
    result = subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(checkout / "scripts/start-local.ps1"),
            "-Mode",
            "prepare",
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(next(line for line in result.stdout.splitlines() if line.startswith("{")))
    assert report["status"] == "prepared"
    assert report["database"] == "current"
    assert report["api"] == "not_started"
    assert configuration.read_bytes() == original_config
    assert database.is_file()
    with socket.socket() as binding:
        binding.bind(("127.0.0.1", 8000))
