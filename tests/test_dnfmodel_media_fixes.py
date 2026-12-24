"""Sound records and the workbench server: defects found while real projects were made, one test each.

No installed game, network or paid service is needed; the sounds are sine waves and the client is a small fake one.
"""
from __future__ import annotations

import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import threading
import unittest
from unittest import mock

try:
    from tests.test_dnfmodel import ROOT, _sine
    from tests.test_dnfmodel_media import FFMPEG, MediaWorkspace
except ImportError:  # run from inside tests/
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_dnfmodel import ROOT, _sine
    from test_dnfmodel_media import FFMPEG, MediaWorkspace

sys.path.insert(0, str(ROOT / "scripts"))
from dnfmodel import audio  # noqa: E402

SERVE = ("import sys; sys.path.insert(0, sys.argv[1]); import server; "
         "httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler); print(httpd.server_address[1],flush=True); httpd.serve_forever()")


def tagged_wav(tag):
    """Half a second of sound whose title is these raw bytes."""
    sound = struct.pack("<4000h", *([3000, -3000] * 2000))
    info = b"INFOINAM" + struct.pack("<I", len(tag)) + tag + b"\0" * (len(tag) % 2)
    body = (b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16) + b"LIST" + struct.pack("<I", len(info)) + info
            + b"data" + struct.pack("<I", len(sound)) + sound)
    return b"RIFF" + struct.pack("<I", len(body)) + body


class Reading(unittest.TestCase):
    def test_a_sound_with_gbk_tags_is_read(self):
        """Some official files carry GBK tags. PyAV up to 18 stops there unless told not to; PyAV 19 has no such option."""
        import av
        data, real = tagged_wav("测试语音".encode("gbk")), av.open

        def strict(file, *args, **kwargs):      # PyAV 12 to 18
            if kwargs.pop("metadata_errors", "strict") == "strict":
                raise UnicodeDecodeError("utf-8", b"\xb2", 0, 1, "invalid start byte")
            return real(file, *args, **kwargs)

        def without_option(file, *args, **kwargs):  # PyAV 19
            if "metadata_errors" in kwargs:
                raise TypeError("open() got an unexpected keyword argument 'metadata_errors'")
            return real(file, *args, **kwargs)

        self.assertGreater(len(audio.decode(data)), 10000)
        for fake in (strict, without_option):
            with self.subTest(fake.__name__), mock.patch.object(av, "open", fake):
                self.assertGreater(len(audio.decode(data)), 10000)

    def test_voice_lines_land_in_the_right_category(self):
        for name, category in (("ft_die", "death"), ("ft_die_02", "death"), ("ft_death", "death"),
                               ("ft_death_powder", "skill"),        # the name of a potion, nobody dies
                               ("ft_diehard_up", "skill"),
                               ("ft_ac_striker_01", "awakening"), ("ft_aq2_vo_nenmaster", "awakening"), ("ft_aq3_vo_grappler", "awakening"),
                               ("ft_atk_01", "normal_attack"), ("ft_dmg_01", "hit"), ("ft_leap_buff", "buff"), ("ft_jump", "skill")):
            self.assertEqual(audio.classify(f"sounds/char/fighter/{name}.ogg", "VOICE"), ("voice", category), name)


class Records(MediaWorkspace):
    def setUp(self):
        super().setUp()
        self.fake_project()
        self.root = self.fake_media_client()
        self.wav = self.base / "看招.wav"
        _sine(self.wav, 0.3)

    def test_the_client_is_read_once_until_it_changes(self):
        self.in_process()
        import dnf_resources
        real, reads = dnf_resources.read_npk, []

        def counted(path):
            reads.append(Path(path).name)
            return real(path)

        with mock.patch.object(dnf_resources, "read_npk", counted), mock.patch.object(audio, "_CATALOGS", {}):
            first = audio.catalog("fighter", with_duration=False)
            again = audio.catalog("fighter", with_duration=False)
            self.assertEqual((again, len(reads)), (first, 1))
            pack = self.root / "SoundPacks" / "sounds_char_fighter.npk"
            from dnf_resources import write_npk
            pack.write_bytes(write_npk([("sounds/char/fighter/ft_new.ogg", b"OggS-a new line")]))
            self.assertEqual([r["path"] for r in audio.catalog("fighter", with_duration=False)["items"]], ["sounds/char/fighter/ft_new.ogg"])

    def test_commands_at_the_same_time_lose_nothing(self):
        slots = ("sounds/char/fighter/ft_1punch.ogg", "sounds/char/fighter/ft_hit.ogg", "sounds/char/fighter/effect/ft_hit.ogg")
        codes = []
        threads = [threading.Thread(target=lambda s=s: codes.append(self.run_cli("audio", "import", "testchar", str(self.wav),
                                                                                 "--slot", s, ok=False).returncode)) for s in slots]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(codes, [0, 0, 0])
        self.assertEqual({i["slot"] for i in self.json_cli("audio", "list", "testchar")["items"]}, set(slots))

    @unittest.skipUnless(FFMPEG, "需要可用的 Vorbis 编码（FFmpeg）")
    def test_an_import_during_processing_is_kept(self):
        self.in_process()
        audio.import_file("testchar", self.wav, "ft_1punch")
        real = audio.encode_ogg

        def encode(*args, **kwargs):
            audio.import_file("testchar", self.wav, "sounds/char/fighter/ft_hit.ogg")
            return real(*args, **kwargs)
        with mock.patch.dict(os.environ, DNFMODEL_FFMPEG=FFMPEG), mock.patch.object(audio, "encode_ogg", encode):
            audio.process("testchar", ["ft_1punch"])
        items = {Path(i["slot"]).stem: bool(i["processed"]) for i in audio.load_manifest("testchar")["items"]}
        self.assertEqual(items, {"ft_1punch": True, "ft_hit": False})


class Requests(MediaWorkspace):
    """A refused POST whose body was never read used to have that body taken for the next request on the connection."""

    def setUp(self):
        super().setUp()
        self.fake_project()
        self.proc = subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", SERVE, str(ROOT / "scripts/workbench")], cwd=self.base,
                                     env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        self.addCleanup(self.proc.stdout.close)
        self.addCleanup(self.proc.wait, 10)
        self.addCleanup(self.proc.kill)
        self.port = int(self.proc.stdout.readline())

    def talk(self, *messages):
        """Every status the server answers to these bytes on one connection, until it closes or falls silent."""
        with socket.create_connection(("127.0.0.1", self.port), timeout=30) as s:
            for m in messages:
                s.sendall(m)
            s.settimeout(3)
            raw = b""
            try:
                while chunk := s.recv(65536):
                    raw += chunk
            except (TimeoutError, ConnectionError):
                pass
        return [int(part.split(b" ", 1)[0]) for part in raw.split(b"HTTP/1.1 ")[1:]]

    def test_an_unread_body_is_never_answered_as_a_request(self):
        health = b"GET /api/health HTTP/1.1\r\nHost: x\r\n\r\n"
        post = "POST /api/p/testchar/event HTTP/1.1\r\nHost: x\r\nContent-Length: {}\r\n{}\r\n"
        self.assertEqual(self.talk(health, health), [200, 200], "one connection carries several requests")
        # What the refused request carries looks like a request of its own.
        smuggled = b"GET /api/dashboard HTTP/1.1\r\nHost: x\r\n\r\n"
        self.assertEqual(self.talk(post.format(300_000, "").encode() + smuggled), [413])
        self.assertEqual(self.talk(post.format("many", "").encode() + smuggled), [400])
        self.assertEqual(self.talk(post.format(len(smuggled), "Origin: https://example.com\r\n").encode() + smuggled, health), [403, 200])

    def test_every_sound_the_import_takes_can_be_played_on_the_page(self):
        sys.path.insert(0, str(ROOT / "scripts" / "workbench"))
        import product
        for suffix in (".mp3", ".wav", ".ogg", ".opus", ".flac", ".m4a", ".aac"):
            self.assertTrue(product.MEDIA[suffix].startswith("audio/"), suffix)


del MediaWorkspace  # imported for its helpers; its own tests run in test_dnfmodel_media

if __name__ == "__main__":
    unittest.main()
