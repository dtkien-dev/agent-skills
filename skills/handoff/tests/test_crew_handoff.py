import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import crew_handoff  # noqa: E402


def sse(*payloads: str) -> list[bytes]:
    lines = [b": keepalive\n", b"\n"]
    for payload in payloads:
        lines += [f"data: {payload}\n".encode(), b"\n"]
    return lines


class FakeClient:
    """Records API calls; answers from canned values."""

    def __init__(self, *, exists=False, folders=(), yolo=False, chat_response=None):
        self.exists, self.folders, self.yolo = exists, list(folders), yolo
        self.chat_response = chat_response
        self.calls = []

    def slot_exists(self, slot):
        self.calls.append(("exists", slot))
        return self.exists

    def json(self, method, path, body=None):
        self.calls.append((method, path, body))
        if path == "/api/chat/folders":
            return self.folders
        if path == "/api/status":
            return {"yolo_active": self.yolo}
        if path == "/api/chat/slots":
            return {"key": body["name"]}
        return {"ok": True}

    def open(self, method, path, body=None, timeout=None):
        self.calls.append((method, path, body))
        return self.chat_response


def fake_response(content_type, body_lines=None, body=b""):
    resp = mock.MagicMock()
    resp.__enter__.return_value = resp
    resp.headers = {"Content-Type": content_type}
    resp.__iter__.return_value = iter(body_lines or [])
    resp.read.return_value = body
    return resp


class ParseTokenOutputTest(unittest.TestCase):
    def test_extracts_base_url_and_token_from_noisy_output(self):
        text = "12:00 WARNING config...\nOpen: http://127.0.0.1:5476/?token=abc.DEF-1&x=1\n"
        self.assertEqual(
            crew_handoff.parse_token_output(text), ("http://127.0.0.1:5476", "abc.DEF-1")
        )

    def test_rejects_output_without_token_url(self):
        with self.assertRaises(ValueError):
            crew_handoff.parse_token_output("gateway not running")


class FindFolderTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.repo = os.path.join(self.root, "repo")
        os.makedirs(os.path.join(self.repo, "src"))
        os.makedirs(os.path.join(self.root, "repo-other"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root)

    def test_picks_deepest_folder_containing_cwd(self):
        folders = [
            {"id": "parent", "project_dir": self.root},
            {"id": "repo", "project_dir": self.repo},
            {"id": "child-no-dir", "project_dir": "", "parent_id": "repo"},
        ]
        found = crew_handoff.find_folder(folders, os.path.join(self.repo, "src"))
        self.assertEqual(found["id"], "repo")

    def test_sibling_with_shared_prefix_does_not_match(self):
        folders = [{"id": "repo", "project_dir": self.repo}]
        self.assertIsNone(crew_handoff.find_folder(folders, os.path.join(self.root, "repo-other")))


class PrepareSlotTest(unittest.TestCase):
    def test_new_session_is_filed_in_matching_folder_and_trusted(self):
        cwd = os.path.realpath(tempfile.gettempdir())
        client = FakeClient(folders=[{"id": "f1", "name": "tmp", "project_dir": cwd}])
        slot = crew_handoff.prepare_slot(client, "handoff-x", "kirocrew-worker", cwd, lambda m: None)
        self.assertEqual(slot, "handoff-x")
        self.assertIn(
            ("POST", "/api/chat/slots", {"name": "handoff-x", "agent": "kirocrew-worker", "folder_id": "f1"}),
            client.calls,
        )
        self.assertIn(("POST", "/api/chat/mode", {"mode": "trust", "slot": "handoff-x"}), client.calls)

    def test_existing_session_is_reused_without_create(self):
        client = FakeClient(exists=True)
        crew_handoff.prepare_slot(client, "handoff-x", "", "/", lambda m: None)
        self.assertFalse(any(c[1] in ("/api/chat/slots", "/api/chat/folders") for c in client.calls))
        self.assertIn(("POST", "/api/chat/mode", {"mode": "trust", "slot": "handoff-x"}), client.calls)

    def test_global_yolo_is_left_alone(self):
        client = FakeClient(exists=True, yolo=True)
        crew_handoff.prepare_slot(client, "handoff-x", "", "/", lambda m: None)
        self.assertFalse(any(c[1] == "/api/chat/mode" for c in client.calls))


class CollectReplyTest(unittest.TestCase):
    def collect(self, *payloads):
        return crew_handoff.collect_reply(crew_handoff.iter_sse_events(sse(*payloads)))

    def test_returns_assistant_rows_and_ignores_tool_rows(self):
        replies, finished = self.collect(
            '{"type": "chunk", "content": "BRI"}',
            '{"type": "tool", "content": "Reading file"}',
            '{"type": "assistant", "content": "first"}',
            '{"type": "assistant", "content": "BRIDGE-OK"}',
            "[DONE]",
        )
        self.assertEqual(replies, ["first", "BRIDGE-OK"])
        self.assertTrue(finished)

    def test_falls_back_to_chunks_when_no_assistant_row(self):
        replies, finished = self.collect(
            '{"type": "chunk", "content": "BRIDGE"}', '{"type": "chunk", "content": "-OK"}', "[DONE]"
        )
        self.assertEqual(replies, ["BRIDGE-OK"])
        self.assertTrue(finished)

    def test_reports_unfinished_stream(self):
        replies, finished = self.collect('{"type": "assistant", "content": "partial"}')
        self.assertEqual(replies, ["partial"])
        self.assertFalse(finished)


class MainTest(unittest.TestCase):
    def setUp(self):
        # These tests model an external harness; the suite itself may run inside Crew.
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(crew_handoff.CREW_SPAWNED_ENV, None)

    def run_main(self, client, argv=("--slot", "handoff-test", "--cwd", "/")):
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(crew_handoff, "mint_token", return_value=("http://127.0.0.1:1", "SECRET")), \
             mock.patch.object(crew_handoff, "CrewClient", return_value=client), \
             mock.patch.object(sys, "stdin", io.StringIO("do the thing")), \
             mock.patch.object(sys, "stdout", stdout), mock.patch.object(sys, "stderr", stderr):
            code = crew_handoff.main(list(argv))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_prints_last_reply_and_never_the_token(self):
        client = FakeClient(chat_response=fake_response(
            "text/event-stream", sse('{"type": "assistant", "content": "BRIDGE-OK"}', "[DONE]")
        ))
        code, out, err = self.run_main(client)
        self.assertEqual((code, out.strip()), (0, "BRIDGE-OK"))
        self.assertNotIn("SECRET", out + err)
        self.assertIn(("POST", "/api/chat", {"slot": "handoff-test", "message": "do the thing"}), client.calls)

    def test_question_reply_exits_4_and_prints_question(self):
        reply = "Started the refactor.\\n\\nHANDOFF-QUESTION:\\n- Question: keep the old API?"
        client = FakeClient(chat_response=fake_response(
            "text/event-stream", sse('{"type": "assistant", "content": "%s"}' % reply, "[DONE]")
        ))
        code, out, err = self.run_main(client)
        self.assertEqual(code, 4)
        self.assertIn("HANDOFF-QUESTION:", out)
        self.assertIn("same --slot", err)

    def test_question_card_is_reported(self):
        logs = []
        crew_handoff.collect_reply(crew_handoff.iter_sse_events(sse(
            '{"type": "tool", "content": "ask_question"}', "[DONE]"
        )), logs.append)
        self.assertTrue(any("question card" in m for m in logs))

    def test_marker_must_start_a_line(self):
        self.assertFalse(crew_handoff.asks_question("I will not use a HANDOFF-QUESTION: block"))

    def test_busy_session_exits_2(self):
        client = FakeClient(chat_response=fake_response(
            "application/json", body=b'{"ok": true, "queued": true}'
        ))
        code, out, _err = self.run_main(client)
        self.assertEqual((code, out), (2, ""))

    def test_rejects_invalid_slot_before_minting(self):
        with mock.patch.object(crew_handoff, "mint_token") as mint, \
             mock.patch.object(sys, "stderr", io.StringIO()):
            self.assertEqual(crew_handoff.main(["--slot", "bad slot"]), 1)
        mint.assert_not_called()

    def test_inside_crew_exits_3_without_minting(self):
        os.environ[crew_handoff.CREW_SPAWNED_ENV] = "1"
        with mock.patch.object(crew_handoff, "mint_token") as mint, \
             mock.patch.object(sys, "stdin", io.StringIO("do the thing")), \
             mock.patch.object(sys, "stderr", io.StringIO()) as err:
            self.assertEqual(crew_handoff.main(["--slot", "handoff-test"]), 3)
        mint.assert_not_called()
        self.assertIn("session-control", err.getvalue())


if __name__ == "__main__":
    unittest.main()
