"""Provider setup reports actionable status and reloads local settings without leaking keys."""
import json
import os
import unittest
from unittest.mock import patch

import llm
from grader.lab import config, reload_config


class LabConfiguration(unittest.TestCase):
    def test_missing_key_explains_which_setting_is_required(self):
        with patch.dict(os.environ, {"MOCK": "0", "LLM_PROVIDER": "openai", "OPENAI_API_KEY": ""}):
            status = config()
        self.assertFalse(status["ready"])
        self.assertEqual(status["required_key"], "OPENAI_API_KEY")
        self.assertIn(".env", status["reason"])

    def test_reload_enables_configured_provider_and_clears_cached_client(self):
        credential = "offline-test-only"
        with patch.dict(os.environ, {"MOCK": "0", "DB_PATH": "original.sqlite"}), \
             patch("dotenv.dotenv_values", return_value={"LLM_PROVIDER": "openrouter",
                   "OPENROUTER_API_KEY": credential, "DB_PATH": "unrelated.sqlite"}), \
             patch.object(llm, "_client", object()), patch.object(llm, "_provider", "openai"):
            status = reload_config()
            self.assertTrue(status["ready"])
            self.assertEqual(status["provider"], "openrouter")
            self.assertIsNone(llm._client)
            self.assertEqual(os.environ["DB_PATH"], "original.sqlite")
            self.assertNotIn(credential, json.dumps(status))
