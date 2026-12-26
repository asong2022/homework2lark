from __future__ import annotations

import pytest

from mistake_notebook_api.api.runtime import (
    build_problem_publisher,
    build_region_detection_provider,
)
from mistake_notebook_api.config import Settings
from mistake_notebook_api.domain.errors import AppError
from mistake_notebook_api.infrastructure.detection.manual import (
    ManualOnlyRegionDetectionProvider,
)
from mistake_notebook_api.infrastructure.publication.lark_cli import (
    LarkCliProblemPublisher,
)


def test_production_defaults_are_manual_framing_and_real_lark_publication() -> None:
    assert Settings.model_fields["region_detection_provider"].default == "manual"
    assert Settings.model_fields["problem_publisher"].default == "lark_cli"
    settings = Settings(region_detection_provider="manual", problem_publisher="lark_cli")

    assert isinstance(build_region_detection_provider(settings), ManualOnlyRegionDetectionProvider)
    assert isinstance(build_problem_publisher(settings), LarkCliProblemPublisher)


def test_health_reports_loaded_configuration_without_echoing_private_values(tmp_path) -> None:
    from fastapi.testclient import TestClient

    from mistake_notebook_api.main import create_app

    options = dict(
        database_url="sqlite:///:memory:",
        storage_root=tmp_path,
        ocr_provider="paddleocr_vl_api",
        region_detection_provider="yescan",
        yescan_api_key_id="BACK_example",
        yescan_api_key="sample-private-setting",
        lark_base_title="private-title",
    )
    revisions = []
    for token in ("first-example-value", "second-example-value"):
        settings = Settings(**options, paddleocr_access_token=token)
        with TestClient(create_app(settings=settings)) as client:
            response = client.get("/api/v1/health")
            assert response.status_code == 200
            health = response.json()
            assert health["regionDetectionReady"] is True
            assert health["ocrConfigured"] is True
            for value in (token, "private-title", "sample-private-setting", "BACK_example"):
                assert value not in response.text
            revisions.append(health)
    assert revisions[0]["runtimeId"] == revisions[1]["runtimeId"]
    assert revisions[0]["configurationId"] != revisions[1]["configurationId"]


@pytest.mark.parametrize(
    ("field", "builder", "expected_code"),
    [
        (
            "region_detection_provider",
            build_region_detection_provider,
            "region_detection_provider_configuration_error",
        ),
        (
            "problem_publisher",
            build_problem_publisher,
            "lark_publisher_configuration_error",
        ),
    ],
)
def test_test_doubles_cannot_be_selected_from_production_configuration(
    field: str, builder: object, expected_code: str
) -> None:
    settings = Settings(**{field: "fake"})
    assert callable(builder)

    with pytest.raises(AppError) as raised:
        builder(settings)

    assert raised.value.code == expected_code
