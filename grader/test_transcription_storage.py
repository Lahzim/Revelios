"""Browser recording payloads retain partial/final provenance without live voice."""

import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import llm
from app.main import app
from db import store
from engine import core


class TranscriptionStorage(unittest.TestCase):
    def test_partial_payload_can_be_finalized_without_duplicate_turns_or_downgrades(self):
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        with patch.object(store, "_conn", connection), patch.dict("os.environ", MOCK="1"), \
             patch.object(llm, "_get_client", side_effect=AssertionError("No live model")), \
             TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as client:
            sid = client.post("/sessions", json={"mode": "voice"}).json()["session_id"]
            self.addCleanup(core._SESSIONS.pop, sid, None)
            partial = {"text": "Recorded partial ", "turn_idx": 1, "source": "voice", "delivery_status": "unverified",
                       "association_status": "matched", "event_id": "input:offline-protocol"}
            path = f"/sessions/{sid}/turn"
            self.assertEqual(client.post(path, json=partial).status_code, 200)
            original = client.get(f"/sessions/{sid}/conversation").json()["messages"]
            self.assertEqual(original[0]["text"], partial["text"])
            self.assertEqual(original[0]["delivery_status"], "unverified")
            final = {**partial, "text": "Recorded partial and final words.", "delivery_status": "final"}
            self.assertEqual(client.post(path, json=final).status_code, 200)
            self.assertEqual(client.post(path, json=partial).status_code, 200)
            messages = client.get(f"/sessions/{sid}/conversation").json()["messages"]
            self.assertEqual(len(messages), 1)
            self.assertEqual(messages[0]["id"], original[0]["id"])
            self.assertEqual(messages[0]["text"], final["text"])
            self.assertEqual(messages[0]["delivery_status"], "final")

    def test_a_conflicting_final_is_not_silently_substituted_for_a_saved_partial(self):
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        with patch.object(store, "_conn", connection), patch.dict("os.environ", MOCK="1"), \
             patch.object(llm, "_get_client", side_effect=AssertionError("No live model")), \
             TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1234)) as client:
            sid = client.post("/sessions", json={"mode": "voice"}).json()["session_id"]
            self.addCleanup(core._SESSIONS.pop, sid, None)
            payload = {"text": "Original partial", "turn_idx": 1, "source": "voice", "delivery_status": "unverified",
                       "association_status": "matched", "event_id": "input:conflicting-protocol"}
            path = f"/sessions/{sid}/turn"
            self.assertEqual(client.post(path, json=payload).status_code, 200)
            self.assertEqual(client.post(path, json={**payload, "text": "Different content", "delivery_status": "final"}).status_code, 409)
            messages = client.get(f"/sessions/{sid}/conversation").json()["messages"]
            self.assertEqual(len(messages), 1)
            self.assertEqual(messages[0]["text"], payload["text"])
            self.assertEqual(messages[0]["delivery_status"], "unverified")
