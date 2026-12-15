import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from aquasolar import chat


class FakeResponse(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


class CloudModelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        patcher = patch.object(chat, 'APP_DIR', self.dir); patcher.start(); self.addCleanup(patcher.stop)

    def test_no_key_file_means_local_model(self):
        self.assertIsNone(chat.cloud_config())
        (self.dir / 'cloud-api-key.txt').write_text('   \n', encoding='utf-8')
        self.assertIsNone(chat.cloud_config())

    def test_cloud_request_shape_and_answer(self):
        (self.dir / 'cloud-api-key.txt').write_text('﻿sk-test-123\n', encoding='utf-8')
        seen = {}
        def fake_urlopen(req, timeout, **kwargs):
            seen['url'] = req.full_url; seen['auth'] = req.get_header('Authorization')
            seen['body'] = json.loads(req.data)
            reply = {'choices': [{'message': {'content': '', 'tool_calls': [{'id': 'c1', 'type': 'function',
                     'function': {'name': 'respond_to_user', 'arguments': '{"message":"Hi"}'}}]}}]}
            return FakeResponse(json.dumps(reply).encode())
        with patch('urllib.request.urlopen', fake_urlopen):
            m = chat.model_chat([{'role': 'user', 'content': 'hello'}])
        self.assertEqual(seen['url'], 'https://api.deepseek.com/chat/completions')
        self.assertEqual(seen['auth'], 'Bearer sk-test-123')
        self.assertEqual(seen['body']['model'], 'deepseek-flash')
        self.assertEqual(seen['body']['thinking'], {'type': 'disabled'})
        self.assertIn('assess_hydro_hybrid', [t['function']['name'] for t in seen['body']['tools']])
        self.assertEqual(m['tool_calls'][0]['function']['name'], 'respond_to_user')

    def test_errors_never_reveal_the_key(self):
        (self.dir / 'cloud-api-key.txt').write_text('sk-secret-999', encoding='utf-8')
        def refuse(req, timeout, **kwargs):
            raise urllib.error.HTTPError(req.full_url, 401, 'Unauthorized', {}, None)
        with patch('urllib.request.urlopen', refuse):
            with self.assertRaises(RuntimeError) as ctx:
                chat.model_chat([{'role': 'user', 'content': 'hello'}])
            status = chat.model_status()
        self.assertNotIn('sk-secret', str(ctx.exception))
        self.assertIn('401', str(ctx.exception))
        self.assertFalse(status['ready']); self.assertNotIn('sk-secret', json.dumps(status))

    def test_config_file_can_switch_provider_but_only_https(self):
        (self.dir / 'cloud-api-key.txt').write_text('k', encoding='utf-8')
        (self.dir / 'cloud-model.json').write_text('{"name":"Other","model":"m1","base_url":"https://example.org/v1"}', encoding='utf-8')
        self.assertEqual(chat.cloud_config()['model'], 'm1')
        (self.dir / 'cloud-model.json').write_text('{"base_url":"http://insecure.example"}', encoding='utf-8')
        self.assertIsNone(chat.cloud_config())


if __name__ == '__main__':
    unittest.main()
