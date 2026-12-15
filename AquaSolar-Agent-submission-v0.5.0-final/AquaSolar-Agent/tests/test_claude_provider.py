import io
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from aquasolar import chat


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ClaudeProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.patch = mock.patch.object(chat, "APP_DIR", self.dir)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_key_prefix_picks_provider(self):
        chat.save_cloud_key("sk-ant-api03-abcdefghijkl_MNOP-qrst")
        cfg = chat.cloud_config()
        self.assertEqual((cfg["provider"], cfg["name"]), ("anthropic", "Claude"))
        self.assertEqual(chat.models_url(cfg), "https://api.anthropic.com/v1/models")
        headers = chat.cloud_headers(cfg)
        self.assertEqual(headers["x-api-key"], "sk-ant-api03-abcdefghijkl_MNOP-qrst")
        self.assertNotIn("Authorization", headers)
        chat.save_cloud_key("sk-deepseekkey123456")
        cfg = chat.cloud_config()
        self.assertEqual(cfg["provider"], "deepseek")
        self.assertEqual(chat.models_url(cfg), "https://api.deepseek.com/models")

    def test_history_conversion(self):
        msgs = [
            {"role": "system", "content": "SYS"},
            {"role": "user", "content": "find lakes"},
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": "toolu_1", "type": "function", "function": {"name": "search_waters", "arguments": "{\"region\":\"Putrajaya\"}"}},
                {"id": "toolu_2", "type": "function", "function": {"name": "list_assessments", "arguments": {}}}]},
            {"role": "tool", "tool_call_id": "toolu_1", "name": "search_waters", "content": "{\"ok\":1}"},
            {"role": "tool", "tool_call_id": "toolu_2", "name": "list_assessments", "content": "{\"ok\":2}"},
        ]
        system, out = chat.to_anthropic(msgs)
        self.assertEqual(system, "SYS")
        self.assertEqual([m["role"] for m in out], ["user", "assistant", "user"])
        self.assertEqual(out[1]["content"][0], {"type": "tool_use", "id": "toolu_1", "name": "search_waters", "input": {"region": "Putrajaya"}})
        self.assertEqual([b["tool_use_id"] for b in out[2]["content"]], ["toolu_1", "toolu_2"])

    def test_response_conversion(self):
        m = chat.from_anthropic({"content": [{"type": "text", "text": "<think>x</think>Checking."},
                                             {"type": "tool_use", "id": "toolu_9", "name": "respond_to_user", "input": {"message": "你好"}}]})
        self.assertEqual(m["content"], "Checking.")
        self.assertEqual(m["tool_calls"][0]["id"], "toolu_9")
        self.assertEqual(json.loads(m["tool_calls"][0]["function"]["arguments"]), {"message": "你好"})

    def test_agent_loop_with_claude(self):
        chat.save_cloud_key("sk-ant-api03-testkey000000")
        sent = []
        replies = [
            {"content": [{"type": "tool_use", "id": "toolu_a", "name": "list_assessments", "input": {}}]},
            {"content": [{"type": "tool_use", "id": "toolu_b", "name": "respond_to_user", "input": {"message": "No saved assessments yet."}}]},
        ]

        def fake_urlopen(req, timeout=None, context=None):
            sent.append((req.full_url, dict(req.header_items()), json.loads(req.data)))
            return FakeResponse(json.dumps(replies[len(sent) - 1]).encode())

        root = self.dir / "data"
        with mock.patch.object(chat.urllib.request, "urlopen", side_effect=fake_urlopen), \
             mock.patch.object(chat, "model_status", return_value={"ready": True}):
            service = chat.ChatService(root)
            job = service.start({"message": "Show my previous assessments"})["id"]
            for _ in range(100):
                if service.jobs[job]["status"] != "running":
                    break
                time.sleep(0.05)
        self.assertEqual(service.jobs[job]["status"], "complete", service.jobs[job].get("error"))
        self.assertEqual(service.jobs[job]["answer"], "No saved assessments yet.")
        url, headers, payload = sent[1]
        self.assertEqual(url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(headers.get("Anthropic-version"), "2023-06-01")
        self.assertEqual(payload["tool_choice"], {"type": "any"})
        self.assertEqual(payload["messages"][-1]["content"][0]["tool_use_id"], "toolu_a")
        self.assertIn("AquaSolar", payload["system"])


if __name__ == "__main__":
    unittest.main()
