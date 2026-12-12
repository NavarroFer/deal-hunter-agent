"""Offline tests for the feedback fix list. No real keys, no outside network."""

from __future__ import annotations

import asyncio
import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import agent
import demo
import feedback

SAMPLE = "The app crashes on upload\nIt crashed and I lost my draft\nPlease add dark mode"
ENV = {"NEBIUS_API_KEY": "test-key", "NEBIUS_MODEL_ID": "test/open-model"}


def model_reply(content, *, usage=True, finish="stop") -> bytes:
    reply = {
        "model": "test/open-model-served",
        "choices": [{"message": {"content": content}, "finish_reason": finish}],
    }
    if usage:
        reply["usage"] = {"prompt_tokens": 90, "completion_tokens": 40, "total_tokens": 130}
    return json.dumps(reply).encode("utf-8")


def topics(*rows) -> str:
    return json.dumps({"topics": [
        {"topic": name, "fix": f"Fix {name}", "severity": severity, "item_ids": ids}
        for name, severity, ids in rows
    ]})


GOOD = topics(("Dark mode", 1, [3]), ("Crashes", 3, [1, 2]))


class MockNebius:
    def __init__(self) -> None:
        self.body = model_reply(GOOD)
        self.status = 200
        self.calls: list[dict] = []
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:
                return

            def do_POST(self) -> None:
                sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                mock.calls.append(
                    {"path": self.path, "auth": self.headers["Authorization"], "body": sent}
                )
                self.send_response(mock.status)
                self.end_headers()
                self.wfile.write(mock.body)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


class LiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mock = MockNebius()
        self.addCleanup(self.mock.close)

    def run_live(self, text=SAMPLE):
        return feedback.analyze(text, env=ENV, base_url=self.mock.url, timeout=5)

    def test_default_endpoint_is_token_factory(self) -> None:
        self.assertEqual(feedback.NEBIUS_BASE_URL, "https://api.tokenfactory.nebius.com/v1")

    def test_success_ranks_topics_and_reports_real_values(self) -> None:
        result = self.run_live()
        self.assertEqual(result["mode"], "live")
        self.assertEqual([t["topic"] for t in result["topics"]], ["Crashes", "Dark mode"])
        self.assertEqual(result["topics"][0]["score"], 6)
        self.assertEqual(result["model"], "test/open-model-served")
        self.assertTrue(result["model_reported"])
        self.assertGreaterEqual(result["elapsed_ms"], 1)
        self.assertEqual(result["usage"]["total_tokens"], 130)
        call = self.mock.calls[0]
        self.assertEqual(call["path"], "/v1/chat/completions")
        self.assertEqual(call["auth"], "Bearer test-key")
        self.assertEqual(call["body"]["model"], "test/open-model")

    def test_missing_usage_is_never_invented(self) -> None:
        self.mock.body = model_reply(GOOD, usage=False)
        result = self.run_live()
        self.assertIsNone(result["usage"])
        self.assertIn("total tokens: not reported", feedback.format_reply(result))

    def test_changed_input_changes_the_request_and_result(self) -> None:
        self.mock.body = model_reply(topics(("Billing", 3, [1])))
        result = self.run_live("I was charged twice")
        self.assertIn("1. I was charged twice", self.mock.calls[0]["body"]["messages"][1]["content"])
        self.assertEqual(result["topics"][0]["items"], ["I was charged twice"])

    def test_think_block_and_code_fence_are_accepted(self) -> None:
        self.mock.body = model_reply(f"<think>{{not json}}</think>\n```json\n{GOOD}\n```")
        self.assertEqual(self.run_live()["mode"], "live")

    def test_skipped_repeated_and_unknown_ids(self) -> None:
        self.mock.body = model_reply(topics(("Crashes", 3, [1, 1, 99, True])))
        result = self.run_live()
        self.assertEqual(result["topics"][0]["count"], 1)
        self.assertEqual(result["topics"][-1]["topic"], "Not sorted by the model")
        self.assertEqual(result["topics"][-1]["count"], 2)

    def test_malformed_output_falls_back_and_is_labelled(self) -> None:
        cases = {
            "plain text": model_reply("Sure! Here are your topics."),
            "broken json": model_reply('{"topics": [}'),
            "wrong shape": model_reply('{"topics": "none"}'),
            "bad severity": model_reply(topics(("Crashes", 9, [1]))),
            "no real items": model_reply(topics(("Ghost", 1, [42]))),
            "null content": model_reply(None),
            "cut off": model_reply(GOOD, finish="length"),
            "no choices": b'{"choices": []}',
            "not json at all": b"<html>gateway</html>",
            "json list": b"[1, 2]",
        }
        for label, body in cases.items():
            with self.subTest(label):
                self.mock.body = body
                result = self.run_live()
                self.assertEqual(result["mode"], "simulated")
                self.assertIn("Malformed", result["live_error"])
                self.assertTrue(result["topics"])
                self.assertIn("(SIMULATED)", feedback.format_reply(result))

    def test_http_error_does_not_leak_the_body_or_key(self) -> None:
        self.mock.status, self.mock.body = 401, b"bad key test-key"
        result = self.run_live()
        self.assertEqual(result["live_error"], "Nebius returned HTTP 401.")
        self.assertNotIn("test-key", json.dumps(result))

    def test_unreachable_server(self) -> None:
        with patch("urllib.request.urlopen", side_effect=TimeoutError()):
            result = self.run_live()
        self.assertEqual(result["mode"], "simulated")
        self.assertIn("TimeoutError", result["live_error"])


class SimulatedTests(unittest.TestCase):
    def test_success_is_marked_simulated_without_model_or_tokens(self) -> None:
        result = feedback.analyze(SAMPLE, env={})
        self.assertEqual(result["mode"], "simulated")
        self.assertEqual(result["topics"][0]["topic"], "Crashes and errors")
        self.assertEqual(
            (result["model"], result["elapsed_ms"], result["usage"]), (None, None, None)
        )

    def test_changed_input_changes_the_result(self) -> None:
        result = feedback.analyze("- checkout charged twice; search is slow", env={})
        self.assertEqual([t["topic"] for t in result["topics"]], ["Payments", "Speed"])

    def test_placeholders_do_not_count_as_live(self) -> None:
        self.assertIsNone(feedback.live_config(
            {"NEBIUS_API_KEY": "your-nebius-api-key", "NEBIUS_MODEL_ID": "x"}
        ))

    def test_bad_input_is_rejected(self) -> None:
        for text in ("", "  \n - \n", "x\n" * 51, "x" * 501):
            with self.subTest(text[:10]), self.assertRaises(ValueError):
                feedback.analyze(text, env={})


class DemoServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = demo.make_server(0, env={})
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def post(self, body: bytes, content_type="application/json"):
        request = urllib.request.Request(
            f"{self.url}/analyze", data=body, headers={"Content-Type": content_type}
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_page_and_analyze(self) -> None:
        with urllib.request.urlopen(self.url, timeout=5) as response:
            self.assertIn(b"Build fix list", response.read())
        status, result = self.post(json.dumps({"text": SAMPLE}).encode())
        self.assertEqual((status, result["mode"]), (200, "simulated"))

    def test_failures(self) -> None:
        self.assertEqual(self.post(b'{"text": ""}')[0], 400)
        self.assertEqual(self.post(b"not json")[0], 400)
        self.assertEqual(self.post(b'{"text": 5}')[0], 400)
        self.assertEqual(self.post(b'{"text": "a"}', "text/plain")[0], 415)


class AgentIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        agent.reset_state()
        blank = {
            "NEBIUS_API_KEY": "",
            "NEBIUS_MODEL_ID": "",
            "OPENAI_API_KEY": "",
            "AGENT_NAME": "",
            "NEXT_PUBLIC_FETCH_HANDLE": "",
        }
        patcher = patch.dict(os.environ, blank)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ask(self, text: str) -> str:
        return asyncio.run(agent.handle_user_query(text, track_usage=False, sla_seconds=5))

    def test_feedback_command_returns_the_fix_list(self) -> None:
        reply = self.ask("@deal-hunter Feedback:\n" + SAMPLE)
        self.assertIn("Prioritized fix list (SIMULATED)", reply)
        self.assertIn("Crashes and errors", reply)

    def test_empty_feedback_command_explains_the_input(self) -> None:
        self.assertIn("at least one feedback item", self.ask("feedback:"))

    def test_other_messages_go_to_deal_hunter(self) -> None:
        reply = self.ask("Give me feedback on my plan")
        self.assertIn("### deal-hunter", reply)
        self.assertNotIn("Prioritized fix list", reply)


if __name__ == "__main__":
    unittest.main(verbosity=2)
