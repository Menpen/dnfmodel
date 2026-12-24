"""style: four fronts to choose from, the chosen one's back, and the pair as Image 1 of every action sheet.

The form, prompts, landing and limits are the new workflow's own files; here they run on a synthetic original and on drawings made
of plain blocks. Nothing is painted and nothing here says whether a picture looks good.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel import ROOT  # noqa: E402
from test_dnfmodel_draw import FakeCodex  # noqa: E402
from test_dnfmodel_flow import Base  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from dnfmodel import style  # noqa: E402
from dnfmodel.common import UserError  # noqa: E402

H3 = ROOT / "skills" / "dnfmodel" / "h3"
SKIN, LINE, WHITE, SHADE, DARK = (247, 191, 167), (39, 47, 39), (255, 255, 255), (199, 183, 199), (39, 31, 39)


def doll(back=False, noise=0.0, tall=118):
    """A pale figure as a 1x sprite: hair, a face with one green eye, a white robe with dark folds and studs, dark shoes."""
    a = np.zeros((tall, 40, 4), np.uint8)

    def box(y0, y1, x0, x1, colour):
        a[y0:y1, x0:x1] = (*colour, 255)

    box(0, 20, 12, 28, (127, 119, 151))
    box(1, 19, 13, 27, SHADE)
    box(1, 7, 16, 27, WHITE)
    if not back:
        box(7, 17, 18, 27, SKIN)
        box(10, 11, 21, 24, LINE)
        box(11, 12, 22, 23, WHITE)
        box(11, 12, 23, 24, (31, 143, 63))
    box(20, tall - 8, 4, 36, (127, 119, 151))
    box(21, tall - 9, 5, 35, WHITE)
    for x in range(7, 34, 6):
        box(24, tall - 9, x, x + 2, SHADE)
    for y in range(28, tall - 12, 9):
        box(y, y + 2, 5, 35, (47, 79, 159))
        for x in range(8, 33, 6):
            box(y + 3, y + 5, x, x + 2, (231, 183, 63))
    box(56, tall - 9, 15, 25, DARK)
    box(tall - 8, tall, 8, 32, DARK)
    if noise:
        rng = np.random.default_rng(1)
        spots = (rng.random(a.shape[:2]) < noise) & (a[..., 3] > 0)
        a[spots, :3] = rng.integers(0, 255, (int(spots.sum()), 3))
    return a


def drawing(sprite, canvas, cell):
    """What the image tool gives back: the canvas with the figure in squares on its right half."""
    with Image.open(canvas) as image:
        a = np.array(image.convert("RGB"))
    big = sprite.repeat(cell, 0).repeat(cell, 1)
    y, x = (1024 // cell - 4) * cell - big.shape[0], 1152 // cell * cell - big.shape[1] // 2 // cell * cell
    part = a[y:y + big.shape[0], x:x + big.shape[1]]
    part[big[..., 3] > 0] = big[big[..., 3] > 0][:, :3]
    return Image.fromarray(a)


class Shared(unittest.TestCase):
    def test_one_standard_for_both_ways_of_working(self):
        self.assertTrue(Path(style.tone().__file__).is_relative_to(H3))
        self.assertFalse(list((ROOT / "scripts" / "dnfmodel" / "data").glob("style*")), "the tables are read from h3, not copied")

    def test_every_class_has_a_face(self):
        self.assertEqual(len(style.classes()), 16)
        for job in style.classes().values():
            ident, row = style.face_of(job["职业"])
            self.assertEqual(style.face_of(ident)[1], row)
            self.assertTrue(14 <= row["头高"] <= 16 and 0 < row["眼高比"] < 1, ident)
            self.assertNotIn("None", style.face_text(ident, row))
        for name, ident in (("女法师", "mage"), ("剑宗", "swordman_at"), ("女鬼剑士", "swordman_at"), ("帝国骑士", "imperialknight")):
            self.assertEqual(style.face_of(name)[0], ident)
        with self.assertRaisesRegex(UserError, "共用素体"):
            style.face_of("黑暗武士")


class Look(FakeCodex, Base):
    """One project from the player's picture to the first action sheet."""

    def setUp(self):
        super().setUp()
        self.design, _ = self.project(frames=136)
        patch = json.loads((self.design / "patch.json").read_text("utf-8"))
        patch["character"]["identity"] = "TODO one paragraph"
        (self.design / "patch.json").write_text(json.dumps(patch, ensure_ascii=False), "utf-8")
        Image.new("RGB", (60, 90), (200, 180, 220)).save(self.design / "front.png")
        self.look = self.design / "定妆"

    def fill(self, **more):
        path = self.look / "清单.json"
        form = json.loads(path.read_text("utf-8"))
        words = {"类型": "浅", "人物": "a calm lady knight", "完整设计": "silver hair; white robe with blue bands", "逐材质明暗": "white runs from pure white to lavender",
                 "花纹": "gold studs", "成片深色": "the robe lining", "花纹集中": "the robe front", "瞳色": "emerald green",
                 "只在自己右边": "one red ribbon in the hair", "只在自己左边": "none", "背面": "a plain white robe back", **more}
        for key, value in words.items():
            form[key]["填"] = value
        path.write_text(json.dumps(form, ensure_ascii=False), "utf-8")

    def ready(self):
        self.run_cli("style", "form", "flowchar")
        self.fill()
        self.cell = json.loads((self.look / "定妆.json").read_text("utf-8"))["格"]

    def put(self, number, view="正面", folder=None, **kind):
        canvas = self.look / ("画布_正面.png" if view == "正面" else f"画布_背面_{number}.png")
        canvas = canvas if canvas.exists() else self.look / "画布_正面.png"
        drawing(doll(back=view == "背面", **kind), canvas, self.cell).save((folder or self.look) / f"候选_{number}_{view}.png")

    def patch_json(self):
        return json.loads((self.design / "patch.json").read_text("utf-8"))

    def test_form_then_prompts(self):
        r = self.json_cli("style", "form", "flowchar")
        self.assertTrue(r["created"] and not r["ok"])
        self.assertEqual(r["references"], 1, "the picture given to `new` is kept as the reference")
        self.assertIn("完整设计", r["problem"])
        self.assertIn("还没填好", self.refused("style", "draw", "flowchar"))
        self.assertNotIn("定妆出图", (self.look / "清单.json").read_text("utf-8"))
        self.fill()
        self.assertTrue(self.json_cli("style", "form", "flowchar")["ok"])
        r = self.json_cli("style", "draw", "flowchar", "--prompts")
        self.assertEqual([Path(p["out"]).name for p in r["pictures"]], [f"候选_{n}_正面.png" for n in (1, 2, 3, 4)])
        self.assertEqual([Path(i).name for i in r["pictures"][0]["images"]], ["标尺_浅.png", "画布_正面.png", "参考_1.png"])
        self.assertEqual(self.calls(), [], "--prompts paints nothing")
        text = (self.look / "提示词_1_正面.txt").read_text("utf-8")
        for part in ("silver hair; white robe with blue bands", "one sixth of the whole figure", "at screen-left only: one red ribbon", "emerald green iris"):
            self.assertIn(part, text)
        self.assertIsNone(re.search(r"@\w*@|[\u4e00-\u9fff]", text.replace("候选_1_正面.png", "")), text)
        self.assertTrue(r["next"].endswith("style land flowchar"))
        self.fill(类型="白")
        self.assertIn("只能写 浅、中、深", self.refused("style", "draw", "flowchar"))

    def test_codex_paints_four_and_the_player_gets_one_chart(self):
        self.ready()
        for n in (1, 2, 3):
            self.put(n, folder=self.pictures, noise=.6 if n == 2 else 0)
        Image.new("RGB", (900, 900), (128, 128, 128)).save(self.pictures / "候选_4_正面.png")
        r = self.json_cli("style", "draw", "flowchar")
        self.assertEqual(len(self.calls()), 4)
        self.assertEqual([(c["number"], c["ok"]) for c in r["candidates"]], [(1, True), (2, False), (3, True)], r)
        self.assertIn("碎", "".join(r["candidates"][1]["redraw"]))
        self.assertIn("900×900", "".join(r["dropped"]))
        self.assertTrue((self.work / r["charts"][0]).is_file())
        with Image.open(self.look / "落格_1_正面.png") as image:
            landed = np.array(image)
        ys, xs = np.nonzero(landed[..., 3])
        self.assertEqual((int(np.ptp(ys)) + 1, int(np.ptp(xs)) + 1), (118, 32), "back to one square a pixel")
        self.assertEqual(list(self.look.glob("标尺_*")), [], "official art is not left in the project")
        # asked again: nothing is missing, and more candidates go on counting
        self.assertIn("--more", self.refused("style", "draw", "flowchar"))
        more = self.json_cli("style", "draw", "flowchar", "--more", "2", "--prompts")
        self.assertEqual([Path(p["out"]).name for p in more["pictures"]], ["候选_5_正面.png", "候选_6_正面.png"])

    def test_choice_back_and_the_sheet_drawn_from_the_pair(self):
        self.ready()
        self.assertIn("先让玩家挑正面", self.refused("style", "back", "flowchar"))
        self.assertIn("style draw flowchar", self.refused("style", "land", "flowchar"))
        self.put(1, noise=.02)
        (self.look / "候选_2_正面.png").write_bytes(b"half a file")
        self.assertIn("打不开", self.refused("style", "land", "flowchar"))
        self.put(2)
        self.run_cli("style", "land", "flowchar")
        self.assertIn("没有 9 号", self.refused("style", "pick", "flowchar", "9"))
        self.assertIn("style back", self.json_cli("style", "pick", "flowchar", "2")["next"])
        self.assertIn("own right side only: one red ribbon", self.patch_json()["character"]["identity"])
        plan = self.json_cli("sheet", "plan", "flowchar", "--clip", "跑步", "--batch", "a")
        self.assertIn("还没有背面", "".join(plan["notes"]))
        r = self.json_cli("style", "back", "flowchar", "--prompts")
        self.assertEqual(Path(r["pictures"][0]["images"][1]).name, "画布_背面_2.png")
        text = (self.look / "提示词_2_背面.txt").read_text("utf-8")
        self.assertIn("a plain white robe back", text)
        self.assertIn("at screen-right only: one red ribbon", text, "seen from behind the sides change over")
        for _ in range(2):   # an unusable picture is kept, and asking again does not paint again
            self.assertIn("没有画出人物\n重画：dnfmodel style back flowchar --redo", self.refused("style", "back", "flowchar"))
        self.put(2, "背面", self.pictures)
        r = self.json_cli("style", "back", "flowchar", "--redo")
        self.assertTrue(r["registered"] and r["verdict"]["ok"], r)
        self.assertEqual([c["name"] for c in self.calls()], ["候选_2_背面.png"] * 2)
        with Image.open(self.work / r["board"]) as board:
            self.assertEqual((board.width % 8, board.height), (0, (118 + 16) * 8))
        plan = self.json_cli("sheet", "plan", "flowchar", "--clip", "跑步", "--batch", "a")
        self.assertEqual(plan["look"], r["board"])
        jobs = json.loads((self.work / plan["draw"]).read_text("utf-8"))["要画的"]
        folder = (self.work / plan["draw"]).parent
        self.assertEqual([(folder / i).resolve() for i in jobs[0]["附图"]], [(self.work / plan["look"]).resolve(), (self.work / plan["pose"]).resolve()])
        prompt = (folder / "prompt.txt").read_text("utf-8")
        self.assertTrue(prompt.startswith("A clean sprite animation sheet"))
        self.assertIn("front view on the left and the back view on the right", prompt)
        self.assertNotIn("clear dark outlines", prompt)
        self.assertIn("Where a pose faces left", prompt, "something is worn on one side only")
        self.run_cli("draw", "--list", str(self.work / plan["draw"]))
        self.assertTrue((folder / "sheet.png").is_file())
        again = self.json_cli("sheet", "plan", "flowchar", "--clip", "跑步", "--batch", "a")
        self.assertEqual(json.loads((self.work / again["draw"]).read_text("utf-8"))["要画的"][0]["存成"], "sheet_2.png")
        # the player changes their mind: the other front has no back yet, and the old one must not go with it
        self.assertFalse(self.json_cli("style", "pick", "flowchar", "1")["back"])
        self.assertFalse((self.look / "背面.png").exists())
        self.assertTrue(self.json_cli("style", "pick", "flowchar", "2")["back"])

    def test_words_written_by_hand_stay(self):
        self.ready()
        self.put(1)
        self.run_cli("style", "land", "flowchar")
        self.run_cli("style", "pick", "flowchar", "1")
        self.fill(人物="a tall lady knight")
        self.run_cli("style", "pick", "flowchar", "1")
        self.assertIn("a tall lady knight", self.patch_json()["character"]["identity"], "its own words follow the form")
        patch = self.patch_json()
        patch["character"]["identity"] = "写好的一段外观"
        (self.design / "patch.json").write_text(json.dumps(patch, ensure_ascii=False), "utf-8")
        self.run_cli("style", "pick", "flowchar", "1")
        self.assertEqual(self.patch_json()["character"]["identity"], "写好的一段外观")

    def test_without_a_chosen_look_sheets_are_as_before(self):
        plan = self.json_cli("sheet", "plan", "flowchar", "--clip", "跑步", "--batch", "b")
        self.assertIsNone(plan["look"])
        jobs = json.loads((self.work / plan["draw"]).read_text("utf-8"))["要画的"]
        self.assertTrue(jobs[0]["附图"][0].endswith("front.png"))
        self.assertIn("clear dark outlines", (self.work / plan["prompt"]).read_text("utf-8"))

    def test_check_one_sprite(self):
        good, bad, big = self.base / "好.png", self.base / "碎.png", self.base / "大.png"
        Image.fromarray(doll()).save(good), Image.fromarray(doll(noise=.6)).save(bad), Image.new("RGB", (700, 900)).save(big)
        row, = self.json_cli("style", "check", str(good))
        self.assertEqual((row["ok"], row["kind"], row["tall"]), (True, "浅", 118))
        self.assertIn("建议重画", self.refused("style", "check", str(good), str(bad)))
        self.assertIn("不是 1 倍大小", self.refused("style", "check", str(big)))


if __name__ == "__main__":
    unittest.main()
