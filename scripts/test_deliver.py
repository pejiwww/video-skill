"""Offline integration checks. No real Arc, COS or MultiSend writes."""
import json
import hashlib
import base64
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit, parse_qs
import deliver as d


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        movie = root / "sample.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=navy:s=160x96:d=1",
                        "-f", "lavfi", "-i", "anullsrc=d=1", "-c:v", "mpeg4", "-c:a", "aac", str(movie)], check=True)
        self.movie = movie.read_bytes()
        self.copy = root / "copy.json"
        self.copy.write_bytes(d.encode(dict(title="样片", description="测试", tags="验收",
                                            ai_generated=True, commercial_content=False)))
        self.objects, self.tasks = {}, []
        self.state, self.rev, self.drop, self.corrupt = "current", 3, False, False
        test = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, data, status=200, mime="application/json"):
                if isinstance(data, dict):
                    data = d.encode(data)
                self.send_response(status)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                path = urlsplit(self.path)
                auth = self.headers.get("Authorization")
                if path.path.startswith("/fabu/"):
                    test.assertIsNone(auth)
                    key = path.path[1:]
                    if key not in test.objects:
                        return self.reply({}, 404)
                    return self.reply(b"bad" if test.corrupt else test.objects[key])
                if path.path.endswith("/final-cut/download"):
                    test.assertIsNone(auth)
                    test.assertEqual(parse_qs(path.query), dict(download_token=["once"], version=["4"],
                                     narration=["with_narration"], subtitles=["burned_subtitles"]))
                    return self.reply(test.movie, mime="video/mp4")
                test.assertEqual(auth, "Bearer arc-test")
                if path.path.endswith("/final-cut"):
                    return self.reply(dict(status=test.state, episode=2, timeline_id="tl-x", version=4,
                                           rendered_at="today", artifact_path="final_cut.mp4",
                                           narration="with_narration", subtitles="burned_subtitles"))
                test.assertEqual(path.path, "/api/v1/projects/p/edit-timelines/tl-x")
                self.reply(dict(timeline=dict(id="tl-x", episode=2), duration=1, revision=test.rev,
                                latest_revision=test.rev))

            def do_PUT(self):
                test.assertIsNone(self.headers.get("Authorization"))
                data = self.rfile.read(int(self.headers["Content-Length"]))
                test.assertEqual(self.headers["Content-MD5"], base64.b64encode(hashlib.md5(data).digest()).decode())
                test.objects[urlsplit(self.path).path[1:]] = data
                if getattr(test, "edit", False):
                    test.rev += 1
                self.reply({})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path.endswith("/download/token"):
                    test.assertEqual(self.headers["Authorization"], "Bearer arc-test")
                    test.assertEqual(body, dict(kind="final_cut", version=4, narration="with_narration",
                                                subtitles="burned_subtitles"))
                    return self.reply(dict(download_token="once"))
                test.assertEqual(self.headers["Authorization"], "Bearer task-test")
                if self.path.endswith("/uploads/presign"):
                    test.assertEqual(set(body), {"review", "files"})
                    files = {}
                    for f in body["files"]:
                        url = base + "/fabu/test/" + body["review"] + "/" + f["name"]
                        mime = "video/mp4" if f["name"] == "final.mp4" else "image/jpeg"
                        files[f["name"]] = dict(url=url, upload_url=url + "?temporary=1", headers={
                            "Content-Type": mime, "Content-Length": str(f["size"]), "Content-MD5": f["md5"]})
                    return self.reply(dict(files=files))
                if self.path.endswith("/visible"):
                    return self.reply(dict(task_ids=body["task_ids"]))
                test.assertEqual(self.path, "/api/v1/tasks")
                test.tasks.append(body)
                if test.drop:
                    return self.reply({}, 503)
                self.reply(dict(task_id=body["task_id"], status="pending"), 201)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = "http://127.0.0.1:" + str(server.server_port)

        for p in (patch.multiple(d, ROOT=root / "private", TASKS=base + "/api/v1", COS=base + "/"),
                  patch.dict(os.environ, ARCREEL_MCP_URL=base + "/mcp", ARCREEL_API_TOKEN="arc-test",
                             MULTISEND_API_KEY="task-test"),
                  patch.object(d, "check_destination", side_effect=lambda url: self.assertTrue(url.startswith(base + "/")))):
            p.start()
            self.addCleanup(p.stop)
        self.params = ["p", "2", "tl-x", "3", "with_narration", "burned_subtitles", "4"]

    def cli(self, *args):
        with patch.object(sys, "argv", ["deliver.py", *map(str, args)]):
            return d.main()

    def test_local_key(self):
        with patch.dict(os.environ, MULTISEND_API_KEY=""), patch.object(d, "credential_store") as backend, \
                patch.object(sys.stdin, "isatty", return_value=True), patch.object(d.getpass, "getpass") as prompt:
            store = backend.return_value
            store.get_password.return_value = None
            with self.assertRaisesRegex(ValueError, "setup-key"):
                self.cli("check-key")
            prompt.return_value = "task-test"
            with patch.object(d, "api", return_value={"task_ids": ["unexpected"]}), self.assertRaises(ValueError):
                self.cli("setup-key")
            store.set_password.assert_not_called()
            prompt.reset_mock()
            store.get_password.return_value = "task-test"
            self.assertEqual(self.cli("setup-key"), {"verified": True, "source": "system"})
            store.set_password.assert_called_once_with(d.SERVICE, d.ACCOUNT, "task-test")
            self.assertEqual(self.cli("check-key")["source"], "system")
            self.assertTrue(self.cli("status", "test")["visible"])
            prompt.assert_called_once()
            self.assertFalse(self.tasks or self.objects)

    def test_windows_store_selection(self):
        from unittest.mock import Mock
        module = Mock()
        with patch.object(sys, "platform", "win32"), patch.dict(sys.modules, {"keyring.backends.Windows": module}):
            self.assertIs(d.credential_store(), module.WinVaultKeyring.return_value)

    def test_environment_override(self):
        with patch.object(d, "credential_store") as backend:
            self.assertEqual(self.cli("check-key")["source"], "environment")
            with self.assertRaises(ValueError):
                self.cli("setup-key")
            backend.assert_not_called()

    def test_agent_cut_without_arc(self):
        path = self.copy.with_name("sample.mp4")
        with patch.object(d, "Arc", side_effect=AssertionError("unexpected Arc call")):
            review = self.cli("prepare-local", path, "--second", "0")["review"]
            self.assertFalse(self.objects or self.tasks)
            path.write_bytes(self.movie + b"changed")
            with self.assertRaisesRegex(ValueError, "定稿已变化"):
                self.cli("draft", review, self.copy)
            self.assertFalse(self.objects or self.tasks)
            path.write_bytes(self.movie)
            self.assertEqual(self.cli("draft", review, self.copy)["status"], "pending")
            self.assertTrue(self.cli("draft", review, self.copy)["visible"])
            self.assertEqual(len(self.tasks), 1)

    def test_default_platform_cover(self):
        review = self.cli("prepare", *self.params)["review"]
        self.cli("draft", review, self.copy)
        self.assertNotIn("cover_image_url", self.tasks[-1])
        self.assertEqual(list(self.objects.values()), [self.movie])

    def test_modes_and_repeat(self):
        review = self.cli("prepare", *self.params, "--second", "0")["review"]
        self.assertEqual(review, self.cli("prepare", *self.params, "--second", "0")["review"])
        for mode in ("draft", "publish"):
            receipt = self.cli(mode, review, self.copy)
            self.assertEqual(receipt["status"], "pending")
            for key in ("video_url", "cover_image_url"):
                self.assertEqual(receipt[key], self.tasks[-1][key])
                self.assertFalse(urlsplit(receipt[key]).query)
            self.assertTrue(self.cli(mode, review, self.copy)["visible"])
        self.assertEqual([t["end_mode"] for t in self.tasks], ["draft", "publish"])
        self.assertNotIn("temporary=", json.dumps(self.tasks))
        self.assertEqual(len(self.objects), 2)
        self.assertIn(self.movie, self.objects.values())

    def test_missing_stale_wrong_version(self):
        for self.state in ("missing", "stale", "blocked"):
            with self.assertRaises(ValueError):
                self.cli("prepare", *self.params)
        self.state = "current"
        with self.assertRaises(ValueError):
            self.cli("prepare", *self.params[:-1], "5")

    def test_bad_readback_and_edit(self):
        review = self.cli("prepare", *self.params, "--second", "0")["review"]
        self.corrupt = True
        with self.assertRaisesRegex(ValueError, "COS"):
            self.cli("draft", review, self.copy)
        self.corrupt, self.edit = False, True
        with self.assertRaisesRegex(ValueError, "修订"):
            self.cli("draft", review, self.copy)
        self.assertFalse(self.tasks)

    def test_lost_receipt(self):
        review = self.cli("prepare", *self.params)["review"]
        self.drop = True
        with self.assertRaises(d.HTTPError):
            self.cli("publish", review, self.copy)
        self.assertTrue(self.cli("publish", review, self.copy)["visible"])
        self.assertEqual(len(self.tasks), 1)

    def test_changed_movie(self):
        review = self.cli("prepare", *self.params)["review"]
        (d.ROOT / review / "final.mp4").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "本地"):
            self.cli("draft", review, self.copy)
        self.assertFalse(self.objects)


if __name__ == "__main__":
    unittest.main()
