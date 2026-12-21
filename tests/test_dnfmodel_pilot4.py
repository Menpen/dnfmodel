"""Four-action pilots exercised through the CLI in a synthetic workspace. No client or personal projects."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel_flow import Base  # noqa: E402
from test_dnfmodel_stage import FIGHTER, MAGE  # noqa: E402


class PilotFour(Base):
    pid = "pilotfour"

    def make(self, clips=FIGHTER, drawn=(), **fields):
        self.design, self.native = self.project(self.pid, max(end for _, _, end in clips) + 1, drawn)
        path = self.design / "patch.json"
        data = json.loads(path.read_text("utf-8"))
        data.update(pilot_policy="four", **fields)
        path.write_text(json.dumps(data), "utf-8")
        self.write_clips(clips)

    def write_clips(self, clips):
        rows = [dict(action=name, name=name, start=start, end=end) for name, start, end in clips]
        (self.design / "clips.json").write_text(json.dumps(dict(clips=rows)), "utf-8")

    def denied(self, msg, *args):
        result = self.run_cli(*args, ok=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn(msg, result.stderr)

    def test_four_group_estimate_uses_local_clips_and_flags_missing_groups(self):
        self.run_cli("brief", "start", self.pid, "--name", "小样计数", "--class", "女格斗家")
        self.run_cli("brief", "set", self.pid, "scope.preset=quick")
        self.assertEqual(self.json_cli("estimate", self.pid)["rig"]["pilot"], 25)
        self.make()
        report = self.json_cli("efficiency", "estimate", self.pid)
        self.assertEqual(report["phases"][0]["frames"], 25)
        self.write_clips([c for c in FIGHTER if c[0] != "战斗待机"])
        self.assertEqual(self.json_cli("pilot", self.pid)["missing_groups"], ["战斗待机"])
        self.assertIn("战斗待机", self.json_cli("status", self.pid)["next"])

    def test_four_groups_are_kept_when_planning_one_sheet_at_a_time(self):
        self.make()
        stages = self.json_cli("stage", self.pid)
        batches = stages["next_batches"]
        self.assertEqual([len(batch["slots"]) for batch in batches], [9, 8, 8])
        self.assertEqual([s for b in batches for s in b["slots"]], list(range(25)))
        self.assertEqual(stages["phases"]["phase1b"]["actions"], ["跳跃"])
        first = self.json_cli("sheet", "plan", self.pid)
        self.assertTrue(first["pilot"])
        self.assertEqual(first["slots"], list(range(9)))
        pilot = self.json_cli("pilot", self.pid)
        self.assertEqual(pilot["actions"], ["休闲待机", "战斗待机", "走路", "奔跑"])
        self.assertEqual(pilot["slots"], list(range(25)))
        self.assertTrue(pilot["recorded"])
        self.assertEqual(self.json_cli("status", self.pid)["pilot"]["groups"], pilot["groups"])
        self.denied("最多 12 帧", "sheet", "plan", self.pid, "--slots", "0-12")
        self.denied("小样还缺", "pilot", self.pid, "review", "--note", "测试")
        self.denied("玩家明确确认", "sheet", "plan", self.pid, "--clip", "跳跃")
        self.denied("玩家明确确认", "sheet", "import", self.pid, str(self.work / first["pose"]),
                    "--batch", first["batch"], "--order", "25")
        self.denied("战斗待机", "pilot", self.pid, "set", "--clip", "休闲待机", "--clip", "奔跑")

    def test_regrouping_blocks_explicit_slots_and_old_batch_import(self):
        self.make()
        batch = self.json_cli("sheet", "plan", self.pid)
        self.assertIn(4, batch["slots"])
        self.write_clips([FIGHTER[0], ("攻击", 4, 8)] + FIGHTER[2:])
        pilot = self.json_cli("pilot", self.pid)
        self.assertTrue(pilot["recorded"])
        self.assertIn(4, pilot["slots"])
        self.assertIn("战斗待机", pilot["group_problem"])
        self.denied("战斗待机", "sheet", "plan", self.pid, "--slots", "4")
        self.denied("战斗待机", "sheet", "import", self.pid, str(self.work / batch["pose"]), "--batch", batch["batch"])
        self.assertEqual(list(self.native.glob("*.png")), [])

    def test_anchor_uses_only_current_player_approved_edited_pixels(self):
        from PIL import Image

        design, native = self.project(self.pid, drawn=range(4, 12))
        edit = design / "workbench/frame_edits/0004.json"
        edit.parent.mkdir(parents=True)
        dot = [253, 277, 100, 175, 249, 255]
        edit.write_text(json.dumps(dict(schema=1, slot=4, offset=[0, 0], pixels=dict(picture=[dot]))), "utf-8")
        self.run_cli("pilot", self.pid, "approve-action", "--clip", "跑步", "--source", "agent")
        self.run_cli("pilot", self.pid, "approve-action", "--clip", "叉腰待机", "--source", "user")
        production = design / "production.json"
        record = json.loads(production.read_text("utf-8"))
        frames = record["approved_actions"]["叉腰待机"]["frames"]
        del frames["6"], frames["7"]  # an old approval without fingerprints for these two slots
        production.write_text(json.dumps(record), "utf-8")
        Image.new("RGBA", (500, 500), "#00ff00").save(native / "0005.png")
        plan = self.json_cli("sheet", "plan", self.pid, "--clip", "走路", "--batch", "one")
        with Image.open(self.work / plan["anchor"]) as anchor:
            colors = {rgb for count, rgb in anchor.getcolors(anchor.width * anchor.height)}
            self.assertIn(tuple(dot[2:5]), colors)
            self.assertNotIn((0, 255, 0), colors)
        edit.unlink()  # even the last matching frame has now changed
        plan = self.json_cli("sheet", "plan", self.pid, "--clip", "走路", "--batch", "none")
        self.assertIsNone(plan["anchor"])
        self.assertNotIn("Image 3", (self.work / plan["prompt"]).read_text("utf-8"))

    def test_canonical_order_and_scope_then_stale_approval(self):
        self.make(MAGE, drawn=range(23), **{"class": "mage"})
        info = self.json_cli("pilot", self.pid)
        self.assertEqual(info["actions"], ["待机站立", "战斗待机", "默认走路", "战斗跑"])
        self.assertEqual([g["slots"][0] for g in info["groups"]], [10, 14, 0, 18])
        stage = self.json_cli("stage", self.pid)
        self.assertFalse(stage["legacy"])  # one extra jump frame cannot skip the pilot
        self.assertEqual(stage["phase"], "phase1a")
        self.assertIn("连续审片", stage["next"])
        self.assertFalse(any(w["kind"] == "approve_pilot" for w in stage["waiting"]))
        self.denied("连续审片", "pilot", self.pid, "approve", "--note", "测试")
        self.denied("连续审片", "pilot", self.pid, "review", "--note", "  ")
        self.run_cli("pilot", self.pid, "review", "--note", "测试记录：连播核对四组循环与握点")
        self.assertTrue(self.json_cli("pilot", self.pid)["reviewed"])
        self.denied("玩家明确确认", "pilot", self.pid, "approve", "--source", "agent", "--note", "测试")
        self.denied("玩家明确确认", "pilot", self.pid, "approve")
        self.run_cli("pilot", self.pid, "approve", "--note", "测试用确认")
        self.assertEqual(self.json_cli("stage", self.pid)["phase"], "await_scope")
        self.denied("是否继续全套", "sheet", "plan", self.pid, "--slots", "23")
        self.run_cli("brief", "set", self.pid, "scope.after_pilot=full")
        self.assertEqual(self.json_cli("stage", self.pid)["phase"], "phase1b")
        self.assertEqual(self.json_cli("sheet", "plan", self.pid, "--next")["slots"], list(range(23, 28)))
        # The same project still has later work. A changed pilot must nevertheless be reviewed again.
        file = self.native / "0018.png"
        original = file.read_bytes()
        file.write_bytes(original + b"changed")
        info = self.json_cli("pilot", self.pid)
        self.assertFalse(info["reviewed"])
        self.assertIsNone(info["approved"])
        self.assertEqual(self.json_cli("stage", self.pid)["phase"], "phase1a")
        self.denied("玩家明确确认", "sheet", "plan", self.pid, "--slots", "23")
        file.write_bytes(original)
        self.assertTrue(self.json_cli("pilot", self.pid)["approved"])

    def test_mage_run_is_a_pilot_action_with_hover_motion_checks(self):
        # The real 174-frame count activates the class rule for 战斗跑. A different hover must not fill this slot.
        self.make(MAGE[:4] + [("悬浮施法", 22, 23), ("其余", 24, 173)],
                  motion_rules={"悬浮施法": {"family": "hover"}}, **{"class": "mage"})
        pilot = self.json_cli("pilot", self.pid, "show")
        self.assertEqual(pilot["missing_groups"], [])
        self.assertEqual(pilot["groups"][-1], dict(id="run", action="战斗跑", label="奔跑", slots=[18, 19, 20, 21]))
        stage = self.json_cli("stage", self.pid)
        action = next(g for g in stage["groups"] if g["action"] == "战斗跑")
        self.assertEqual((action["phase"], action["family"]), ("phase1a", "hover"))
        self.assertFalse(any("跑步" in gap for gap in stage["gaps"]))
        self.write_clips(MAGE[:3] + [("悬浮施法", 22, 23), ("其余", 24, 173)])
        self.assertEqual(self.json_cli("pilot", self.pid)["missing_groups"], ["奔跑"])

    def test_missing_family_does_not_use_a_stale_index(self):
        self.make([("待机", 0, 3), ("待辨认", 4, 7), ("走路", 8, 15), ("跑步", 16, 23)], drawn=range(24))
        index = self.work / "materials" / (self.pid + "_source") / "pilot" / "index.json"
        index.parent.mkdir()
        index.write_text(json.dumps([dict(action="战斗待机", slots=[4, 5, 6, 7])]), "utf-8")
        self.assertEqual(self.json_cli("pilot", self.pid)["missing_groups"], ["战斗待机"])
        self.denied("战斗待机", "pilot", self.pid, "approve", "--note", "测试")
        self.assertIn("战斗待机", self.json_cli("stage", self.pid)["next"])
        self.assertIn("战斗待机", self.json_cli("status", self.pid)["next"])
        self.write_clips([("待机", 0, 3), ("战斗待机", 4, 7), ("走路", 8, 15), ("跑步", 16, 23)])
        selected = self.json_cli("pilot", self.pid, "set", "--clip", "待机", "--slots", "4-23")
        self.assertEqual(selected["actions"], ["待机", "战斗待机", "走路", "跑步"])

    def test_project_rules_and_an_oversize_clip(self):
        self.make([("长呼吸", 0, 13), ("架势", 14, 16), ("走路", 17, 19), ("跑步", 20, 22)],
                  motion_rules={"长呼吸": {"family": "idle"}, "架势": {"family": "battle_idle"}})
        stage = self.json_cli("stage", self.pid)
        self.assertEqual([b["slots"] for b in stage["next_batches"]], [list(range(12)), [12, 13], list(range(14, 23))])
        sheet = self.json_cli("sheet", "plan", self.pid, "--next")
        self.assertEqual(sheet["slots"], list(range(12)))
        self.assertEqual(self.json_cli("pilot", self.pid)["slots"], list(range(23)))

    def test_long_clip_finishes_separately_after_resume(self):
        self.make([("待机", 0, 13), ("战斗待机", 14, 16), ("走路", 17, 19), ("跑步", 20, 22)], drawn=range(12))
        sheet = self.json_cli("sheet", "plan", self.pid)
        self.assertEqual(sheet["slots"], [12, 13])
        self.assertEqual(sheet["actions"], ["待机"])
        self.assertEqual(self.json_cli("pilot", self.pid)["slots"], list(range(23)))

    def test_explicit_legacy_choice_is_unchanged(self):
        self.project(self.pid, drawn=range(4, 12))
        self.run_cli("pilot", self.pid, "set", "--clip", "叉腰待机", "--clip", "跑步")
        self.run_cli("pilot", self.pid, "approve")
        info = self.json_cli("pilot", self.pid)
        self.assertFalse(info["four_required"])
        self.assertEqual(info["actions"], ["叉腰待机", "跑步"])
        self.assertTrue(info["approved"])


if __name__ == "__main__":
    unittest.main()
