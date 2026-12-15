import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aquasolar import chat


class ApiKeyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.patch = mock.patch.object(chat, "APP_DIR", self.dir)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_save_shows_only_last_four_characters(self):
        info = chat.save_cloud_key("  sk-abcdef1234567890wxyz \n")
        self.assertEqual((self.dir / "cloud-api-key.txt").read_text(encoding="utf-8"), "sk-abcdef1234567890wxyz")
        self.assertTrue(info["has_key"])
        self.assertEqual(info["key_hint"], "…wxyz")
        self.assertNotIn("abcdef", str(info))
        self.assertEqual(chat.cloud_config()["key"], "sk-abcdef1234567890wxyz")

    def test_rejects_bad_keys_and_keeps_old_one(self):
        chat.save_cloud_key("sk-goodkey12345")
        for bad in ("short", "sk-has space 123", "sk-line\nbreak123", "x" * 201, "sk-ключ12345"):
            with self.assertRaises(ValueError):
                chat.save_cloud_key(bad)
        self.assertEqual((self.dir / "cloud-api-key.txt").read_text(encoding="utf-8"), "sk-goodkey12345")

    def test_empty_key_removes_file(self):
        chat.save_cloud_key("sk-goodkey12345")
        info = chat.save_cloud_key("")
        self.assertFalse((self.dir / "cloud-api-key.txt").exists())
        self.assertEqual(info, {"has_key": False, "key_hint": "", "message": "API key removed."})
        self.assertFalse(chat.save_cloud_key("")["has_key"])  # removing twice is fine

    def test_no_key_message_points_to_button(self):
        with mock.patch.object(chat.urllib.request, "urlopen", side_effect=OSError("offline")):
            status = chat.model_status()
        self.assertFalse(status["ready"])
        self.assertIn("API key", status["error"])


if __name__ == "__main__":
    unittest.main()
