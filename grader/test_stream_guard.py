"""Replay an actual whitespace-stall prefix through an offline streaming transport."""

import json
import sqlite3
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import llm
from db import store
from grader.assessment import Findings, Release, validate
from grader.output_schema import decode_output, output_schema
from grader.test_pipeline import outputs, station


def chunk(text=None, finish=None, usage=None):
    return SimpleNamespace(model="gpt-4o-mini", usage=usage, choices=[] if text is None and finish is None else [
        SimpleNamespace(delta=SimpleNamespace(content=text), finish_reason=finish),
    ])


class Stream:
    def __init__(self, chunks):
        self.chunks = chunks
        self.consumed = 0
        self.closed = False

    def __iter__(self):
        for item in self.chunks:
            self.consumed += 1
            if isinstance(item, Exception):
                raise item
            yield item

    def close(self):
        self.closed = True


class GuardedGeneration(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.client = MagicMock()
        self.client.with_options.return_value = self.client
        stack.enter_context(patch.object(llm, "_get_client", return_value=(self.client, "openai")))
        stack.enter_context(patch.dict("os.environ", MOCK="0"))
        self.log = stack.enter_context(patch.object(llm.store, "log_llm_call"))

    def run_stream(self, stream):
        self.client.chat.completions.create.return_value = stream
        return llm.complete_json([], purpose="grader", session_id="offline-stream", model="gpt-4o-mini",
                                 max_tokens=4000, request_timeout=300, stream_guard=True)

    def test_actual_failure_prefix_is_stopped_after_128_whitespace_characters(self):
        path = Path(__file__).resolve().parents[1] / "fixtures/assessment_failures/forced_null_whitespace.json"
        recording = json.loads(path.read_text(encoding="utf-8"))
        prefix = recording["output"]["partial_response_preview"]["prefix"].rstrip()
        self.assertTrue(prefix.endswith('"question_turn_id":'))
        self.assertTrue(recording["output"]["partial_response_preview"]["suffix"].isspace())
        stream = Stream([chunk(prefix)] + [chunk(" " * 32) for _ in range(100)])
        with self.assertRaises(llm.IncompleteResponseError) as caught:
            self.run_stream(stream)
        self.assertEqual(caught.exception.finish_reason, "whitespace_loop")
        self.assertEqual(stream.consumed, 5)
        self.assertTrue(stream.closed)
        self.assertEqual(caught.exception.output_tokens, None)
        self.assertEqual(self.log.call_args.args[4:6], (None, None))
        self.client.chat.completions.create.assert_called_once()
        self.client.with_options.assert_called_once_with(timeout=300, max_retries=0)
        self.assertTrue(self.client.chat.completions.create.call_args.kwargs["stream"])
        self.assertEqual(self.client.chat.completions.create.call_args.kwargs["stream_options"], {"include_usage": True})

    def test_complete_json_preserves_quoted_whitespace_and_records_final_usage(self):
        value = {"text": 'a "quoted" value, a \\ and ' + " " * 200}
        text = json.dumps(value)
        stream = Stream([chunk(char) for char in text] + [chunk(finish="stop"), chunk(usage=SimpleNamespace(
            prompt_tokens=80, completion_tokens=95,
        ))])
        self.assertEqual(self.run_stream(stream), value)
        self.assertTrue(stream.closed)
        self.assertEqual(self.log.call_args.args[4:6], (80, 95))

    def test_length_stop_retains_real_usage_but_does_not_parse_partial_json(self):
        stream = Stream([chunk('{"score":'), chunk(finish="length"), chunk(usage=SimpleNamespace(
            prompt_tokens=100, completion_tokens=4000,
        ))])
        with self.assertRaises(llm.IncompleteResponseError) as caught:
            self.run_stream(stream)
        self.assertEqual(caught.exception.finish_reason, "length")
        self.assertEqual(caught.exception.output_tokens, 4000)
        self.assertEqual(self.log.call_args.args[4:6], (100, 4000))
        self.assertTrue(stream.closed)

    def test_stream_disconnect_closes_the_connection_without_retries_or_fake_usage(self):
        stream = Stream([chunk('{"score":'), RuntimeError("Offline transport interruption")])
        with self.assertRaises(RuntimeError):
            self.run_stream(stream)
        self.assertTrue(stream.closed)
        self.assertEqual(self.log.call_args.args[4:6], (None, None))
        self.client.chat.completions.create.assert_called_once()

    def test_stream_without_a_finish_marker_never_becomes_a_grade(self):
        stream = Stream([chunk('{"score":2}')])
        with self.assertRaises(llm.IncompleteResponseError):
            self.run_stream(stream)
        self.assertTrue(stream.closed)

    def test_stream_also_checks_the_five_minute_deadline(self):
        stream = Stream([chunk('{"score":2}')])
        with patch.object(llm.time, "perf_counter", side_effect=[0, 301, 302]), self.assertRaises(TimeoutError):
            self.run_stream(stream)
        self.assertTrue(stream.closed)
        self.assertEqual(self.log.call_args.args[4:6], (None, None))


class ServerOwnedFields(unittest.TestCase):
    def test_whole_interview_question_id_is_omitted_from_generation_and_restored_as_null(self):
        snapshot = station()
        snapshot["release"]["assessment_scope"] = "conversation"
        release = Release.model_validate(snapshot["release"])
        schema = output_schema(Findings.model_json_schema(), "grading", release, snapshot["turns"], True)
        for variant in schema["$defs"]["RequiredRating"]["anyOf"]:
            self.assertNotIn("question_turn_id", variant["properties"])
        raw = outputs()[1]
        rating = raw["criteria"]["opening"]
        rating.pop("question_turn_id")
        rating["student_evidence"] = rating.pop("evidence")
        rating["evidence"] = []
        decoded = decode_output("grading", raw)
        self.assertIsNone(decoded["criteria"]["opening"]["question_turn_id"])
        validate(Findings.model_validate(decoded), release, snapshot["turns"])

    def test_withheld_score_is_server_null_and_invalid_supplied_scores_are_not_overwritten(self):
        rating = {"status": "unable_to_assess", "rationale": "Insufficient evidence", "evidence": []}
        decoded = decode_output("grading", {"criteria": {"opening": rating}})["criteria"]["opening"]
        self.assertIsNone(decoded["score"])
        self.assertIsNone(decoded["question_turn_id"])
        self.assertNotIn("score", rating)
        malformed = decode_output("grading", {"criteria": {"opening": {**rating, "score": 2}}})
        self.assertEqual(malformed["criteria"]["opening"]["score"], 2)
        snapshot = station()
        with self.assertRaisesRegex(ValueError, "invalid score"):
            validate(Findings.model_validate({**malformed, "integrity_flags": [], "strengths": [], "actions": []}),
                     Release.model_validate(snapshot["release"]), snapshot["turns"])

    def test_usage_summary_marks_an_interrupted_stream_as_unknown_instead_of_zero_cost(self):
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        self.addCleanup(connection.close)
        with patch.object(store, "_conn", connection):
            store.init_db()
            store.log_llm_call("offline", "grader", "openai", "test", None, None, 100)
            usage = store.usage_summary()[0]
        self.assertEqual(usage["calls"], 1)
        self.assertEqual(usage["calls_without_usage"], 1)
        self.assertIsNone(usage["input_tokens"])
        self.assertIsNone(usage["output_tokens"])
