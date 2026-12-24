"""Four-group review over HTTP, including a real worker reading synthetic avatar and weapon archives."""
import os
import tempfile
import io
import json
from pathlib import Path
import subprocess
import sys
import urllib.error

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_workbench_player import DESIGN_ID, ROOT, ServerCase, make_workspace  # noqa: E402

BASE = f"/api/p/{DESIGN_ID}"


class PilotWorkbench(ServerCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="dnfmodel pilot ")
        cls.base = Path(cls.temp.name)
        cls.work = cls.base / "workspace"
        cls.design, cls.native = make_workspace(cls.work)
        cls.env = dict(os.environ, DNFMODEL_HOME=str(cls.work), DNFMODEL_STATE=str(cls.base / "state"))
        cls.env.pop("PATCH_ID", None)
        cls.env.pop("PYTHONPATH", None)
        cls.write_before_start()
        cls.token = os.urandom(16).hex()
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import server; server.STOP_TOKEN=sys.argv[2]; "
                "httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler); "
                "print(httpd.server_address[1],flush=True); httpd.serve_forever(); httpd.server_close(); "
                "[server._stop_worker(w) for w in server.workers.values()]")
        cls.proc = subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", code, str(ROOT / "scripts/workbench"), cls.token],
                                    cwd=cls.base, env=cls.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True, encoding="utf-8")
        line = cls.proc.stdout.readline().strip()
        if not line.isdigit():
            cls.proc.kill()
            raise RuntimeError("server did not start: " + line + cls.proc.stderr.read())
        cls.url = f"http://127.0.0.1:{line}"

    @classmethod
    def tearDownClass(cls):
        try:
            cls().post("/api/shutdown", dict(token=cls.token))
            cls.proc.wait(10)
        finally:
            super().tearDownClass()

    @classmethod
    def write_before_start(cls):
        previous_path = sys.path[:]
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            from dnf_resources import write_npk, write_v2
        finally:
            sys.path[:] = previous_path
        game = cls.base / "ImagePacks2"
        game.mkdir()
        cls.env.update(DNF_IMAGEPACKS2=str(game), PYTHONDONTWRITEBYTECODE="1")
        patch = cls.design / "patch.json"
        data = json.loads(patch.read_text("utf-8"))
        body = "skin/ft_body0000"
        data.update(body=body, composite_order=[body], figure_layers=[body], cover_layers=[], standing_frames=[4, 5],
                    weapon=dict(label="拳套", kind="boxglove", layers=["ft_glove0000a"]),
                    partial_review=True, pilot_policy="four", frames=10, review_frames={"4": dict(delay_ms=250)})
        patch.write_text(json.dumps(data), "utf-8")
        clips = [dict(name=name, start=i * 2, end=i * 2 + 1)
                 for i, name in enumerate(["奔跑", "战斗待机", "休闲待机", "走路", "普通攻击"])]
        (cls.design / "clips.json").write_text(json.dumps(dict(clips=clips)), "utf-8")
        (cls.design / "production.json").write_text("{}", "utf-8")
        ref = cls.work / "materials" / data["materials"] / "reference_composite" / "frames"
        ref.mkdir(parents=True)
        for group, layer, size, color in [("avatar", body, (54, 144), "#995544"),
                                         ("weapon", "boxglove/ft_glove0000a", (18, 20), "#ffbb22")]:
            frame = Image.new("RGBA", size, color)
            meta = []
            for i in range(10):
                x = (215 if group == "avatar" else 264) + i * 2
                y = 182 if group == "avatar" else 270
                meta.append(dict(canvas_width=500, canvas_height=500, x=x, y=y))
                if group == "avatar":
                    old = Image.new("RGBA", (500, 500))
                    old.paste(frame, (x, y))
                    old.save(ref / f"{i:04d}.png")
                    if i < 8:
                        new = Image.new("RGBA", (500, 500))
                        new.paste(Image.new("RGBA", size, "#4466bb"), (x, y))
                        new.save(cls.native / f"{i:04d}.png")
            path = f"sprite/character/fighter/equipment/{group}/{layer}.img"
            archive = game / f"sprite_character_fighter_equipment_{group}_{layer.split('/')[0]}.NPK"
            archive.write_bytes(write_npk([(path, write_v2([frame] * 10, meta))]))

    def command(self, lines):
        script = "import sys; sys.path.insert(0,sys.argv[1]); from dnfmodel import plan, baseline; " + lines
        subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", script, str(ROOT / "scripts")],
                       check=True, cwd=self.base, env=self.env, timeout=60)

    def test_pilot(self):
        state = self.get_json(BASE + "/state?refresh=1")
        pilot = state["pilot"]
        self.assertEqual([g["slots"] for g in pilot["groups"]], [[4, 5], [2, 3], [6, 7], [0, 1]])
        self.assertFalse(pilot["reviewed"])
        self.assertFalse(state["baseline"])
        self.assertEqual(self.post(BASE + "/decision", dict(button="pilot_continue"))[0], 400)
        unit = next(u for u in state["assets"][0]["units"] if u["id"] == "休闲待机")
        from urllib.parse import urlencode

        def atlas(side):
            _, raw, content = self.get(BASE + "/atlas?" + urlencode(dict(asset="character", unit=unit["id"], side=side, weapon=1)))
            self.assertEqual(content, "image/webp")
            return Image.open(io.BytesIO(raw)).convert("RGBA")

        body, old, new = map(atlas, ["mannequin", "native", "new"])
        self.assertEqual(body.size, new.size)
        self.assertEqual(body.size, old.size)
        self.assertEqual(body.getchannel(0).tobytes(), body.getchannel(1).tobytes())
        self.assertEqual(body.getchannel(0).tobytes(), body.getchannel(2).tobytes())
        x, y = unit["box"][:2]
        self.assertEqual(body.getpixel((230 - x, 200 - y))[3], 255)
        self.assertEqual(body.getpixel((284 - x, 280 - y))[3], 0)
        for im in old, new:
            self.assertEqual(im.getpixel((284 - x, 280 - y)), (255, 187, 34, 255))
        self.command("plan.review_pilot('wbtest', 'synthetic comparison')")
        self.assertTrue(self.get_json(BASE + "/player")["pilot"]["reviewed"])
        self.assertEqual(self.post(BASE + "/decision", dict(button="pilot_continue"))[0], 200)
        self.assertFalse(self.get_json(BASE + "/state")["pilot"]["approved"])
        self.command("plan.approve_pilot('wbtest','test'); baseline.set_baseline('wbproj',5,'all','test','fixture')")
        state = self.get_json(BASE + "/state")
        self.assertTrue(state["pilot"]["approved"] and state["baseline"])
        self.assertEqual(self.get(BASE + "/baseline")[2], "image/png")
        next((self.design / "baseline" / "versions").glob("*/board.png")).write_bytes(b"invalid")
        self.assertIn("baseline_error", self.get_json(BASE + "/state"))
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.get(BASE + "/baseline")
        self.assertEqual(error.exception.code, 400)
        (self.native / "0002.png").unlink()
        self.assertEqual(self.post(BASE + "/decision", dict(button="pilot_continue"))[0], 400)
        state = self.get_json(BASE + "/state?refresh=1")
        self.assertFalse(state["pilot"]["reviewed"])
        self.assertNotIn("战斗待机", [u["id"] for u in state["assets"][0]["units"]])
