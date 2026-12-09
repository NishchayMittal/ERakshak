import asyncio
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

# Ensure backend root is on sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.connectors.reverse_image import ReverseImageConnector


def _make_fake_vision_module():
    """Create a fake google.cloud.vision module so tests run without google-cloud-vision installed."""
    google_mod = sys.modules.get("google") or types.ModuleType("google")
    cloud_mod = getattr(google_mod, "cloud", None) or types.ModuleType("google.cloud")
    vision_mod = types.ModuleType("google.cloud.vision")
    vision_mod.ImageAnnotatorClient = MagicMock()
    vision_mod.Image = MagicMock()
    cloud_mod.vision = vision_mod
    google_mod.cloud = cloud_mod
    return {
        "google": google_mod,
        "google.cloud": cloud_mod,
        "google.cloud.vision": vision_mod,
    }, vision_mod


class TestVisionRateLimit(unittest.TestCase):
    def setUp(self):
        self.connector = ReverseImageConnector()
        self.patcher_env = patch.dict(os.environ, {"GOOGLE_APPLICATION_CREDENTIALS": "dummy_path.json"})
        self.patcher_env.start()
        fake_mods, self.fake_vision = _make_fake_vision_module()
        self.patcher_modules = patch.dict(sys.modules, fake_mods)
        self.patcher_modules.start()

    def tearDown(self):
        self.patcher_modules.stop()
        self.patcher_env.stop()

    def test_rate_limit_under_limit(self):
        """Verify that when under the monthly quota, Vision API is called and findings are returned."""
        mock_match = MagicMock()
        mock_match.url = "https://example.com/exact.jpg"
        mock_web = MagicMock()
        mock_web.full_matching_images = [mock_match]
        mock_web.pages_with_matching_images = []
        mock_web.web_entities = []
        mock_response = MagicMock()
        mock_response.web_detection = mock_web
        self.fake_vision.ImageAnnotatorClient.return_value.web_detection.return_value = mock_response

        with patch("app.connectors.reverse_image._check_and_increment_image_quota", return_value=123) as mock_quota:
            with patch("builtins.open", unittest.mock.mock_open(read_data=b"dummy_bytes")), \
                 patch("os.path.exists", return_value=True):
                findings = asyncio.run(self.connector.run("ronaldo.jpg"))

        mock_quota.assert_called_once()
        self.fake_vision.ImageAnnotatorClient.assert_called_once()
        self.assertTrue(len(findings) > 0)
        self.assertEqual(findings[0].result_value, "https://example.com/exact.jpg")

    def test_rate_limit_exceeded(self):
        """Verify that when the monthly quota is exceeded, Vision API is blocked and mock data is returned."""
        with patch(
            "app.connectors.reverse_image._check_and_increment_image_quota",
            side_effect=RuntimeError("Google Vision API monthly quota of 1000 requests exceeded."),
        ):
            findings = asyncio.run(self.connector.run("ronaldo.jpg"))

        self.fake_vision.ImageAnnotatorClient.assert_not_called()
        self.assertTrue(len(findings) > 0)
        self.assertEqual(findings[0].result_value, "Cristiano Ronaldo")

    def test_rate_limit_redis_offline_fail_closed(self):
        """Verify that when credentials are missing, Vision API is skipped and mock data is returned."""
        with patch.dict(os.environ, {"GOOGLE_APPLICATION_CREDENTIALS": ""}):
            findings = asyncio.run(self.connector.run("ronaldo.jpg"))

        self.fake_vision.ImageAnnotatorClient.assert_not_called()
        self.assertTrue(len(findings) > 0)
        self.assertEqual(findings[0].result_value, "Cristiano Ronaldo")

    def test_rate_limit_redis_error_fail_closed(self):
        """Verify that when quota verification raises a DB error, the check fails closed and returns mock data."""
        with patch(
            "app.connectors.reverse_image._check_and_increment_image_quota",
            side_effect=RuntimeError("Could not verify API quota. Request blocked for safety."),
        ):
            findings = asyncio.run(self.connector.run("ronaldo.jpg"))

        self.fake_vision.ImageAnnotatorClient.assert_not_called()
        self.assertTrue(len(findings) > 0)
        self.assertEqual(findings[0].result_value, "Cristiano Ronaldo")


if __name__ == "__main__":
    unittest.main()
