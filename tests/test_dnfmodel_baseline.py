"""Visual baselines use reviewed pixels, persist across workspaces and accompany repair packages."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sys
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel_flow import Base, ROOT  # noqa: E402


PID = "flowchar"


class Baseline(Base):
    def setUp(self):
        super().setUp()
        self.design, self.native = self.project(drawn=range(4, 12))
        self.folder = self.design / "baseline"
        self.save = ("baseline", "set", PID, "--frame", "5", "--parts", "all", "--note", "红衣短发")
        self.quote = ("--confirmed-by", "就按第五帧的样子")

    def approve(self, source="user"):
        self.run_cli("pilot", PID, "approve-action", "--clip", "叉腰待机", "--source", source)

    def refused(self, *args):
        result = self.run_cli(*args, "--json", ok=False)
        self.assertEqual(result.returncode, 1, result)
        self.assertNotIn("Traceback", result.stderr)
        return json.loads(result.stdout)["error"]

    def test_requires_real_approval_and_a_separate_decision(self):
        self.assertFalse(self.json_cli("baseline", "show", PID)["active"])
        self.assertIn("确认", self.refused(*self.save, *self.quote))
        self.approve("agent")
        self.assertIn("确认", self.refused(*self.save, *self.quote))
        self.approve()
        production = self.design / "production.json"
        before = production.read_bytes()
        self.assertIn("确认", self.refused(*self.save))
        self.assertIn("确认", self.refused(*self.save, "--confirmed-by", "  "))
        self.assertIn("画布", self.refused(*self.save, *self.quote, "--crop", "460,300,41,20"))
        self.assertIn("可见", self.refused(*self.save, *self.quote, "--crop", "0,0,10,10"))
        Image.new("RGBA", (500, 500), "#1582ee").save(self.native / "0004.png")
        self.assertIn("确认", self.refused(*self.save, *self.quote))
        self.assertEqual(before, production.read_bytes())
        self.assertFalse(self.folder.exists())

    def test_edited_pixels_partial_update_and_move(self):
        edit = self.design / "workbench" / "frame_edits" / "0004.json"
        edit.parent.mkdir(parents=True)
        dot = [253, 277, 100, 175, 249, 255]
        edit.write_text(json.dumps(dict(schema=1, slot=4, offset=[0, 0], pixels=dict(picture=[dot]))), "utf-8")
        self.approve()
        first = self.json_cli(*self.save, *self.quote)
        self.assertFalse(first["missing"])
        self.assertEqual(len(first["references"]), 2)
        item = first["parts"]["hair"]
        self.assertEqual(item["source"]["slot"], 4)
        self.assertEqual(item["confirmed_by"], self.quote[1])
        stored = self.work / item["image"]
        with Image.open(stored) as image:
            self.assertEqual(image.getpixel(tuple(dot[:2])), tuple(dot[2:]))
        edit.unlink()
        (self.native / "0004.png").unlink()
        self.assertEqual(self.json_cli("baseline", "show", PID), first)
        second = self.json_cli("baseline", "set", PID, "--frame", "6", "--parts", "头脸,hair", "--note", "刘海到眉毛",
                               "--confirmed-by", "脸和头发照第六帧", "--crop", "235,260,43,37")
        self.assertEqual(second["parts"]["face"]["box"], [235, 260, 278, 297])
        self.assertEqual(second["parts"]["outfit"], first["parts"]["outfit"])
        self.assertEqual(len(second["references"]), 3)
        self.assertNotEqual(first["board"], second["board"])
        self.assertEqual(item["frame_sha256"], hashlib.sha256(stored.read_bytes()).hexdigest())
        moved = self.base / "搬家"
        shutil.copytree(self.work, moved)
        after = json.loads(self.run_cli("baseline", "show", PID, "--history", "--json", env={"DNFMODEL_HOME": str(moved)}).stdout)
        self.assertEqual(len(after.pop("history")), 2)
        self.assertEqual(after, second)
        sys.path.insert(0, str(ROOT / "scripts"))
        from dnfmodel.baseline import approved_reference
        self.assertEqual(approved_reference(moved, PID), moved / after["board"])
        for path in after["references"] + first["references"]:
            self.assertFalse(Path(path).is_absolute())
            self.assertTrue((moved / path).is_file())

    def test_damage_stops_prepare_and_update(self):
        self.approve()
        saved = self.json_cli(*self.save, *self.quote)
        board = self.work / saved["board"]
        for path in (board, board.with_name("frame.png"), board.with_name("manifest.json"), self.folder / "index.json"):
            content = path.read_bytes()
            path.write_bytes(b"{}")
            self.assertIn("损坏", self.refused("baseline", "show", PID))
            path.write_bytes(content)
        board.unlink()
        self.assertIn("损坏", self.refused("repair", "prepare", PID, "--frame", "10", "--whole"))
        self.assertIn("损坏", self.refused(*self.save, *self.quote))
        self.assertFalse((self.design / "repair").exists())

    def test_job_bundles_approved_look_for_local_and_whole_repairs(self):
        self.approve()
        result = self.json_cli(*self.save, *self.quote)
        for options in (("--whole",), ("--part", "手")):
            job = self.json_cli("repair", "prepare", PID, "--frame", "10", *options)
            folder = self.work / job["folder"]
            self.assertEqual(json.loads((folder / "job.json").read_text("utf-8"))["baseline"], result)
            prompt = (folder / "prompt.md").read_text("utf-8")
            self.assertIn("红衣短发", prompt)
            self.assertIn("baseline/board.png", prompt)
            self.assertIn("baseline/board.png", job["next"])
            for i, name in enumerate(("baseline/board.png", "baseline/frame_1.png")):
                self.assertIn(name, job["files"])
                self.assertIn(job["folder"] + "/" + name, job["references"])
                self.assertEqual((folder / name).read_bytes(), (self.work / result["references"][i]).read_bytes())

    def test_sheet_uses_only_selected_look_and_keeps_previous_set(self):
        self.approve()
        result = self.json_cli("baseline", "set", PID, "--frame", "5", "--parts", "发型", "--note", "眉上短发", *self.quote)
        self.assertEqual(result["missing"], ["face", "outfit", "palette", "silhouette"])
        sheet = self.json_cli("sheet", "plan", PID, "--clip", "走路", "--batch", "walk")
        self.assertEqual(sheet["baseline"], result)
        self.assertIn(result["prompt"], (self.work / sheet["prompt"]).read_text("utf-8"))
        self.json_cli(*self.save, *self.quote)
        self.assertTrue((self.work / sheet["baseline"]["board"]).is_file())
        (self.work / result["board"]).unlink()
        self.assertTrue(self.json_cli("baseline", "show", PID)["active"])
        self.assertIn("损坏", self.refused("baseline", "show", PID, "--history"))


if __name__ == "__main__":
    unittest.main()
