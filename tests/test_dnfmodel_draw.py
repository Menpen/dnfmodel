"""draw: pictures painted by the player's Codex. A stand-in program plays Codex here, nothing is painted and no allowance is used."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel import ROOT, Workspace  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from dnfmodel import draw  # noqa: E402

# Writes down every call in a file of its own (four run at once), then does what FAKE_MODE says. A picture in FAKE_PICTURES with the wanted name is "painted".
FAKE = '''import json, os, re, shutil, sys, time
sys.stdout.reconfigure(encoding="utf-8")
args, mode = sys.argv[1:], os.environ.get("FAKE_MODE", "ok")
if args[:2] == ["login", "status"]:
    print("Not logged in" if mode == "login" else "Logged in")
    sys.exit(1 if mode == "login" else 0)
piped = args[-1] == "-"
prompt = sys.stdin.buffer.read().decode("utf-8") if piped else args[-1]
began = time.time()
name = re.search(r"save the result as (\\S+[.]png)", prompt).group(1)
row = dict(prompt=prompt, piped=piped, name=name, cwd=os.getcwd(), images=[b for a, b in zip(args, args[1:]) if a == "-i"], args=args[:6])
if mode == "slow":
    time.sleep(1)
if mode == "limit":
    print("ERROR: You've hit your usage limit.")
elif mode == "broken":
    open(name, "wb").write(b"not a picture")
elif mode in ("ok", "slow") or mode == "half" and "_1_" in name:
    ready = os.path.join(os.environ.get("FAKE_PICTURES", ""), name)
    if os.path.isfile(ready):
        shutil.copyfile(ready, name)
    else:
        from PIL import Image
        Image.new("RGB", (30, 20), (9, 9, 9)).save(name)
    print("tokens used\\n31,234")
with open(os.path.join(os.environ["FAKE_CALLS"], f"{time.time_ns()}_{os.getpid()}.json"), "w", encoding="utf-8") as f:
    json.dump(dict(row, began=began, ended=time.time()), f, ensure_ascii=False)
sys.exit(1 if mode == "limit" else 0)
'''


class FakeCodex(Workspace):
    """A workspace whose only Codex is the stand-in, found on the PATH the way npm installs one (`codex.cmd` on Windows)."""

    def setUp(self):
        super().setUp()
        self.called, self.pictures, tools = self.base / "calls", self.base / "画好的", self.base / "tools"
        for folder in (self.called, self.pictures, tools):
            folder.mkdir()
        self.fake = tools / "fake.py"
        self.fake.write_text(FAKE, "utf-8")
        if os.name == "nt":
            (tools / "codex.cmd").write_text(f'@"{sys.executable}" -X utf8 "%~dp0fake.py" %*\r\n', "mbcs", newline="")
        else:
            (tools / "codex").write_text(f'#!/bin/sh\nexec "{sys.executable}" -X utf8 "{self.fake}" "$@"\n', "utf-8")
            (tools / "codex").chmod(0o755)
        self.env.update(LOCALAPPDATA=str(self.base / "没有桌面版"), FAKE_CALLS=str(self.called), FAKE_PICTURES=str(self.pictures))
        system = os.environ.get("SystemRoot")   # without the folders where a real Codex may be
        self.env["PATH"] = os.pathsep.join([str(tools), *([system + r"\System32", system] if system else ["/usr/bin", "/bin"])])

    def calls(self):
        return [json.loads(p.read_text("utf-8")) for p in sorted(self.called.glob("*.json"))]

    def refused(self, *args, mode="ok", **env):
        r = self.run_cli(*args, ok=False, env=dict(FAKE_MODE=mode, **env))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout + r.stderr


class Draw(FakeCodex):
    def setUp(self):
        super().setUp()
        self.folder = self.base / "出图"
        self.folder.mkdir()
        for name in ("甲.png", "乙.png"):
            Image.new("RGB", (8, 8)).save(self.folder / name)
        (self.folder / "话.txt").write_text("A knight.\nTwo lines, “quotes” and 100% \"plain\" text.", "utf-8")

    def listing(self, names, images=("甲.png",)):
        path = self.folder / "出图清单.json"
        path.write_text(json.dumps({"要画的": [{"提示词": "话.txt", "附图": list(images), "存成": n} for n in names]}, ensure_ascii=False), "utf-8")
        return str(path)

    def test_one_picture(self):
        out = self.folder / "新图.png"
        args = ("draw", "--prompt", str(self.folder / "话.txt"), "--image", str(self.folder / "甲.png"), str(self.folder / "乙.png"), "--out", str(out))
        r = self.run_cli(*args, "--json")
        row, = json.loads(r.stdout)["pictures"]
        self.assertTrue(row["ok"] and out.is_file())
        self.assertEqual(row["tokens"], 31234)
        self.assertIn("Codex 额度", r.stderr)
        call, = self.calls()
        self.assertEqual([Path(i).name for i in call["images"]], ["甲.png", "乙.png"])
        self.assertTrue(call["prompt"].endswith("A knight.\nTwo lines, “quotes” and 100% \"plain\" text."), call["prompt"])
        self.assertIn("save the result as 新图.png", call["prompt"])
        self.assertEqual(Path(call["cwd"]).name, "出图")
        self.assertEqual(call["args"][:4], ["exec", "--skip-git-repo-check", "-s", "workspace-write"])
        self.assertIn("不覆盖", self.refused(*args))
        self.assertEqual(len(self.calls()), 1)

    def test_a_list_paints_what_is_missing_four_at_a_time(self):
        path = self.listing([f"{n}.png" for n in "一二三四五六"])
        Image.new("RGB", (5, 5)).save(self.folder / "二.png")
        r = json.loads(self.run_cli("draw", "--list", path, "--json", env=dict(FAKE_MODE="slow")).stdout)
        self.assertTrue(r["ok"])
        self.assertEqual([bool(p.get("skipped")) for p in r["pictures"]], [False, True, False, False, False, False])
        with Image.open(self.folder / "二.png") as image:
            self.assertEqual(image.size, (5, 5), "a finished picture is not painted over")
        calls = self.calls()
        self.assertEqual(sorted(c["name"] for c in calls), sorted(f"{n}.png" for n in "一三四五六"))
        together = max(sum(o["began"] <= c["began"] < o["ended"] for o in calls) for c in calls)
        self.assertTrue(2 <= together <= 4, together)

    def test_every_failure_is_one_sentence_and_one_try(self):
        for n, (mode, words) in enumerate((("limit", "额度用完"), ("login", "没有登录"), ("nothing", "没有存下图片"), ("broken", "打不开")), 1):
            with self.subTest(mode):
                text = self.refused("draw", "--list", self.listing(["坏.png"]), mode=mode)
                self.assertIn(words, text)
                self.assertIn("没有自动重试", text)
                self.assertEqual(len(self.calls()), n)
                self.assertFalse((self.folder / "坏.png").exists())

    def test_no_codex(self):
        text = self.refused("draw", "--list", self.listing(["图.png"]), PATH=str(self.base))
        self.assertIn("没有 Codex 桌面版", text)

    def test_what_is_wrong_is_said_before_anything_is_painted(self):
        self.assertIn("找不到附图", self.refused("draw", "--list", self.listing(["图.png"], ["没有.png"])))
        self.assertIn("只写文件名", self.refused("draw", "--list", self.listing(["../图.png"])))
        self.assertIn("名字不同", self.refused("draw", "--list", self.listing(["图.png", "图.png"])))
        self.assertIn("一次最多", self.refused("draw", "--list", self.listing([f"{n}.png" for n in range(17)])))
        self.assertIn("找不到出图清单", self.refused("draw", "--list", str(self.base / "没有.json")))
        self.assertIn("--prompt", self.refused("draw", "--out", "图.png"))
        self.assertEqual(self.calls(), [])


class Program(unittest.TestCase):
    def test_the_newest_desktop_program_comes_first(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as folder:
            for k, name in enumerate(("a", "b", "c")):
                path = Path(folder) / "OpenAI" / "Codex" / "bin" / name / "codex.exe"
                path.parent.mkdir(parents=True)
                path.touch()
                os.utime(path, (0, [5, 9, 7][k]))
            with mock.patch.dict(os.environ, LOCALAPPDATA=folder):
                self.assertEqual(Path(draw.codex()[0]).parent.name, "b")

    def test_a_real_program_gets_the_prompt_as_an_argument(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as folder:
            fake, calls, prompt = Path(folder) / "fake.py", Path(folder) / "calls", 'First line.\nSecond "line".'
            fake.write_text(FAKE, "utf-8")
            calls.mkdir()
            with mock.patch.dict(os.environ, FAKE_CALLS=str(calls), FAKE_PICTURES=""):
                row = draw._paint([sys.executable, str(fake)], dict(prompt=prompt, images=[], out=Path(folder) / "p.png"))
                self.assertTrue(row["ok"], row)
                with mock.patch.object(draw, "WAIT", .2), mock.patch.dict(os.environ, FAKE_MODE="slow"):
                    late = draw._paint([sys.executable, str(fake)], dict(prompt=prompt, images=[], out=Path(folder) / "q.png"))
            first = json.loads(min(calls.glob("*.json")).read_text("utf-8"))
        self.assertFalse(first["piped"])
        self.assertTrue(first["prompt"].endswith(prompt))
        self.assertFalse(late["ok"])
        self.assertIn("没有画完", late["why"])


if __name__ == "__main__":
    unittest.main()
