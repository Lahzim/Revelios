"""Persistence and measurement regressions without provider access."""
import sqlite3
import unittest
from unittest.mock import patch

from db import store
from eval.assessment_metrics import compare


class PersistenceAndMetrics(unittest.TestCase):
    def test_session_lease_excludes_a_second_worker(self):
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        self.addCleanup(conn.close)
        with patch.object(store, "_conn", conn):
            store.init_db()
            token = store.claim_assessment("session")
            self.assertIsNotNone(token)
            self.assertIsNone(store.claim_assessment("session"))
            store.release_assessment("session", "wrong-owner")
            self.assertIsNone(store.claim_assessment("session"))
            store.release_assessment("session", token)
            self.assertIsNotNone(store.claim_assessment("session"))

    def test_metrics_count_scoring_of_unassessable_evidence(self):
        labels = [{"session_id": "s", "criteria": {"a": {"status": "unable_to_assess", "score": None}}}]
        reports = [{"session_id": "s", "criteria": {"a": {"status": "rated", "score": 0}}}]
        result = compare(labels, reports)
        self.assertEqual(result["model_rated_educator_unassessable"], 1)
        self.assertIsNone(result["paired_score_agreement"])
        with self.assertRaises(ValueError):
            compare(labels, [])
