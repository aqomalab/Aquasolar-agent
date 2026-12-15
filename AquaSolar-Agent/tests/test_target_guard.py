import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from aquasolar import chat


class TargetGuardTests(unittest.TestCase):
    def test_user_targets(self):
        self.assertEqual(chat.user_targets(["在厦门大学马来西亚分校附近找一个合适的水体"]), set())
        self.assertEqual(chat.user_targets(["Find water in Putrajaya for a 1 MWp project"]), {1.0})
        self.assertEqual(chat.user_targets(["每年3000万千瓦时"]), {27.273})
        self.assertEqual(chat.user_targets(["10 million kWh a year"]), {9.091})
        self.assertEqual(chat.user_targets(["室温 25度"]), set())

    def test_refuses_invented_target(self):
        with self.assertRaisesRegex(ValueError, "has not given"):
            chat.check_user_target({"target_mwp": 5.0}, ["find a suitable lake near XMUM"])
        with self.assertRaisesRegex(ValueError, "not one the user gave"):
            chat.check_user_target({"target_mwp": 5.0}, ["a 1 MWp project please"])
        chat.check_user_target({"target_mwp": 10.0}, ["1 MWp first", "now try 10 MWp"])  # a later message may change it
        chat.check_user_target({"target_mwp": 5.0}, None)  # no conversation context: no check

    def test_agent_asks_instead_of_assuming(self):
        calls = []

        def model(messages):
            calls.append(messages)
            if len(calls) == 1:
                return {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {
                    "name": "search_waters", "arguments": json.dumps({"region": "Sepang", "country": "Malaysia", "target": "5 MWp"})}}]}
            return {"role": "assistant", "content": "", "tool_calls": [{"id": "c2", "type": "function", "function": {
                "name": "respond_to_user", "arguments": json.dumps({"message": "What size do you want, for example 1 MWp?"})}}]}

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(chat, "model_status", return_value={"ready": True}):
            service = chat.ChatService(Path(tmp), model=model)
            with mock.patch.object(chat, "locate", side_effect=AssertionError("no search may run")):
                job = service.start({"message": "在厦门大学马来西亚分校附近找一个合适的水体"})["id"]
                for _ in range(100):
                    if service.jobs[job]["status"] != "running":
                        break
                    time.sleep(0.05)
        self.assertEqual(service.jobs[job]["status"], "complete", service.jobs[job].get("error"))
        tool_reply = json.loads(calls[1][-1]["content"])
        self.assertIn("has not given", tool_reply["error"])
        self.assertIn("1 MWp", service.jobs[job]["answer"])


if __name__ == "__main__":
    unittest.main()
