"""A record that somebody has open while it is replaced. Windows refuses that rename, and the command failed because of it."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

try:
    from tests.test_dnfmodel import ROOT, _sine
    from tests.test_dnfmodel_media import MediaWorkspace
except ImportError:  # run from inside tests/
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_dnfmodel import ROOT, _sine
    from test_dnfmodel_media import MediaWorkspace

sys.path.insert(0, str(ROOT / "scripts"))
import dnfmodel_env as env  # noqa: E402

WINDOWS = os.name == "nt"


class BusyFile(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="dnfmodel 占用 ")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "manifest.json"
        env.atomic_write_json(self.path, {"v": 1})

    def value(self):
        return json.loads(self.path.read_text("utf-8"))["v"]

    @unittest.skipUnless(WINDOWS, "only Windows refuses to replace an open file")
    def test_a_write_waits_for_a_reader_that_lets_go(self):
        reader = self.path.open("rb")
        self.addCleanup(reader.close)
        with mock.patch("time.sleep", lambda s: reader.close()):  # the first retry finds the file free
            env.atomic_write_json(self.path, {"v": 2})
        self.assertEqual(self.value(), 2)

    @unittest.skipUnless(WINDOWS, "only Windows refuses to replace an open file")
    def test_a_file_that_stays_open_is_left_whole_and_says_why(self):
        with self.path.open("rb"), mock.patch.object(env, "BUSY_SECONDS", .05):
            with self.assertRaisesRegex(PermissionError, "被别的程序占用.*没有改动"):
                env.atomic_write_json(self.path, {"v": 2})
        self.assertEqual(self.value(), 1)
        self.assertEqual([p.name for p in self.folder.iterdir()], ["manifest.json"], "no temporary file is left")

    def test_a_read_only_file_is_refused_at_once(self):
        self.path.chmod(0o444)
        self.addCleanup(self.path.chmod, 0o666)
        denied = mock.Mock(side_effect=PermissionError(13, "denied"))
        with mock.patch.object(env.os, "replace", denied), mock.patch.object(env.os, "access", lambda *a: False):
            with self.assertRaises(PermissionError):
                env.atomic_write_json(self.path, {"v": 2})
        self.assertEqual(denied.call_count, 1)

    def test_threads_of_one_process_take_turns(self):
        """The server's own page refresh and import: the write starts only when the read is done, without any retry."""
        opened, go, real = threading.Event(), threading.Event(), Path.read_text

        def slow(path, *args, **kwargs):
            with path.open("rb"):
                opened.set()
                self.assertTrue(go.wait(20))
                return real(path, *args, **kwargs)

        got, retries = [], []
        with mock.patch.object(Path, "read_text", slow), mock.patch("time.sleep", retries.append):
            reader = threading.Thread(target=lambda: got.append(json.loads(env.read_text(self.path))["v"]))
            reader.start()
            self.assertTrue(opened.wait(20))
            writer = threading.Thread(target=env.atomic_write_json, args=(self.path, {"v": 2}))
            writer.start()
            writer.join(.3)
            self.assertTrue(writer.is_alive(), "the write waits for its turn")
            go.set()
            reader.join(20)
            writer.join(20)
        self.assertEqual((got, retries, self.value()), ([1], [], 2))


@unittest.skipUnless(WINDOWS, "only Windows refuses to replace an open file")
class BusyManifest(MediaWorkspace):
    """A real command: another program has the sound manifest open at the very moment the import swaps it."""

    def test_an_import_survives_another_program_reading_the_manifest(self):
        self.fake_project()
        self.fake_media_client()
        wav = self.base / "看招.wav"
        _sine(wav, 0.3)
        self.json_cli("audio", "import", "testchar", str(wav), "--slot", "ft_1punch")
        folder = self.work / "design" / "testchar" / "audio"
        answer = []
        with (folder / "manifest.json").open("rb"):
            command = threading.Thread(target=lambda: answer.append(self.run_cli(
                "audio", "import", "testchar", str(wav), "--slot", "sounds/char/fighter/ft_hit.ogg", ok=False)))
            command.start()
            seen = None  # held until the command has run into it: it ended, or its finished file has been waiting a while
            while command.is_alive() and (seen is None or time.monotonic() < seen + .3):
                if seen is None and list(folder.glob("*.tmp")):
                    seen = time.monotonic()
                time.sleep(.002)
        command.join(60)
        self.assertEqual(answer[0].returncode, 0, answer[0].stdout + answer[0].stderr)
        self.assertIsNotNone(seen, "the import really met the open file")
        self.assertEqual(len(self.json_cli("audio", "list", "testchar")["items"]), 2)
        self.assertEqual(list(folder.glob("*.tmp")), [])


del MediaWorkspace  # imported for its helpers; its own tests run in test_dnfmodel_media

if __name__ == "__main__":
    unittest.main()
