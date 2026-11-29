"""A model timeout must not become a permanent learner report."""

import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from db import store


class SessionTimeout(unittest.TestCase):
    def test_session_timeout_remains_retryable_and_does_not_publish_a_grade(self):
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        with patch.object(store, "_conn", connection), patch.dict("os.environ", MOCK="1"), \
             TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as client:
            session_id = client.post("/sessions", json={"mode": "text"}).json()["session_id"]
            timeout = {"status": "unable_to_assess", "mock": False, "reason_codes": ["provider_timeout"],
                       "criteria": {}, "strengths": [], "actions": []}
            with patch("grader.router.assess", return_value=timeout):
                response = client.post(f"/sessions/{session_id}/end", json={})
            self.assertEqual(response.status_code, 503)
            self.assertIsNone(store.get_report(session_id))
