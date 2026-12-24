"""video build targets: whose Buff video or cut-in a file is, by the client's own names."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel import ROOT  # noqa: E402
from test_dnfmodel_media import MediaWorkspace  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from dnfmodel import video  # noqa: E402

CUT = "sprite/character/{}/effect/cutin/{}.img"


class Owners(unittest.TestCase):
    def test_cutins_are_told_apart_by_folder_and_side(self):
        self.assertIs(video._img_owner(CUT.format("fighter", "fighter_some_skill"), "fighter"), True)
        self.assertIs(video._img_owner(CUT.format("fighter", "atfighter_some_skill"), "fighter"), False)
        self.assertIs(video._img_owner(CUT.format("fighter", "atfighter_some_skill"), "fighter_at"), True)
        self.assertIs(video._img_owner(CUT.format("mage", "mage_some_skill"), "fighter"), False)

    def test_every_buff_prefix_belongs_to_one_class(self):
        self.assertEqual(len(set(video.BUFF_PREFIX.values())), len(video.BUFF_PREFIX))
        self.assertEqual(video.BUFF_PREFIX["imperialknight"], "17")


class BuffNames(MediaWorkspace):
    def project(self, cls, name):
        self.fake_project()
        path = self.work / "design" / "testchar" / "patch.json"
        path.write_text(json.dumps(dict(json.loads(path.read_text("utf-8")), **{"class": cls}), ensure_ascii=False), "utf-8")
        registry = self.work / "design" / "projects.json"
        data = json.loads(registry.read_text("utf-8"))
        data["projects"][0]["class"] = name
        registry.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        folder = self.fake_game() / "Video" / "Character" / "Cutscene_buf"
        folder.mkdir(parents=True)
        for file in ("17_imperial_F_buf_break.bk2", "04_fighter_F_buf_test.bk2"):
            (folder / file).write_bytes(b"BIK-not-real")
        self.in_process()

    def test_imperial_knight_has_her_own_prefix(self):
        """She used to have none, so every one of her Buff videos needed --custom-path."""
        self.project("imperialknight", "帝国骑士")
        self.assertEqual(video._check_buff("testchar", "17_imperial_f_buf_break.bk2", False)[:2], ("17_imperial_F_buf_break.bk2", True))
        with self.assertRaisesRegex(video.UserError, "不是本工程职业"):
            video._check_buff("testchar", "04_fighter_F_buf_test.bk2", False)

    def test_another_class_may_not_take_it(self):
        self.project("fighter", "女格斗家")
        with self.assertRaisesRegex(video.UserError, "imperialknight"):
            video._check_buff("testchar", "17_imperial_F_buf_break.bk2", False)


del MediaWorkspace  # imported for its helpers; its own tests run in test_dnfmodel_media

if __name__ == "__main__":
    unittest.main()
