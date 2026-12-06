"""Status surface contract.

A silently degraded shield is worse than no shield: the README promises
three layers, and a model that failed to load leaves two. Operators need
a way to ask the server what is actually running. detector_status() must
report state WITHOUT triggering the lazy model load — asking "are you
ready?" must never kick off a 400MB download.
"""

import sys
from unittest.mock import MagicMock, patch

sys.modules["torch"] = MagicMock()
sys.modules["transformers"] = MagicMock()

from shield_mcp.server import detector_status  # noqa: E402
from shield_mcp.utils import config as config_module  # noqa: E402


@patch("shield_mcp.detectors.ml_models.pipeline")
def test_status_reports_ml_not_loaded_without_loading(mock_pipeline):
    status = detector_status()

    mock_pipeline.assert_not_called()
    assert status["ml_status"] == "not_loaded"
    assert status["model_name"] == config_module.config.model_name
    assert status["offline_mode"] is config_module.config.offline_mode
    assert status["risk_threshold"] == config_module.config.risk_threshold


@patch("shield_mcp.detectors.ml_models.pipeline")
def test_status_reports_failed_load(mock_pipeline):
    mock_pipeline.side_effect = OSError("no network")
    from shield_mcp.detectors.ml_models import MLDetector

    detector = MLDetector()
    detector.check("probe")

    with patch("shield_mcp.server.ml_detector", detector):
        status = detector_status()
    assert status["ml_status"] == "failed"


@patch("shield_mcp.detectors.ml_models.pipeline")
def test_status_reports_loaded(mock_pipeline):
    mock_pipeline.return_value = MagicMock(return_value=[{"label": "SAFE", "score": 0.99}])
    from shield_mcp.detectors.ml_models import MLDetector

    detector = MLDetector()
    detector.check("probe")

    with patch("shield_mcp.server.ml_detector", detector):
        status = detector_status()
    assert status["ml_status"] == "loaded"
