"""craft: which way to draw. A stand-in toolkit answers with fixed verdicts; no GPU, model, game or real toolkit is needed."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel import ROOT, Workspace  # noqa: E402

STUB = '''import json, os, sys
a = sys.argv[1:]
print("一行无关输出")
if os.environ.get("STUB_BROKEN"): sys.exit("自检坏了")
role = a[a.index("--职业") + 1] if "--职业" in a else None
status = os.environ.get("STUB_JOB", "ready")
print(json.dumps(dict(ok=True, schema=1, gpu=dict(verdict=os.environ.get("STUB_GPU", "ok"), text="显卡"),
    job=dict(asked=role, name=role, status=status, missing=[], text="") if role else None, jobs={},
    setup=dict(ready=not os.environ.get("STUB_MISSING"), download_gb=35.1), roles=[dict(name="旧友", job="女法师")]), ensure_ascii=False))
'''


class Craft(Workspace):
    def setUp(self):
        super().setUp()
        self.kit = self.base / "工具 包"
        (self.kit / "引擎").mkdir(parents=True)
        (self.kit / "新工艺.py").write_text(STUB, "utf-8")
        (self.kit / "引擎" / "judge.py").write_text("", "utf-8")
        self.config = self.work / ".local" / "craft.json"

    def craft(self, *args, **env):
        env.setdefault("DNFMODEL_CRAFT_KIT", str(self.kit))
        return json.loads(self.run_cli("craft", *args, "--json", env={**self.env, **env}).stdout)

    def test_ready_computer_and_job_use_the_new_way(self):
        r = self.craft("--role", "女法师", "--name", "新角色")
        self.assertEqual((r["route"], r["trial"], r["needs_consent"], r["warnings"]), ("new", False, False, []))
        self.assertTrue(r["toolkit"]["launcher"].endswith("新工艺.cmd"))

    def test_untested_computer_records_one_take_first(self):
        r = self.craft("--role", "女法师", STUB_GPU="untested")
        self.assertEqual((r["route"], r["trial"]), ("new", True))
        self.assertIn("先录一段", r["reason"])

    def test_weak_computer_or_unfinished_job_fall_back_with_a_reason(self):
        for env, word in ((dict(STUB_GPU="insufficient"), "跑不动"), (dict(STUB_JOB="partial"), "还没整理完"),
                          (dict(STUB_JOB="none"), "还没整理完"), (dict(STUB_JOB="unknown"), "没认出职业")):
            with self.subTest(env):
                r = self.craft("--role", "女枪手", **env)
                self.assertEqual((r["route"], r["tell_player"]), ("old", True))
                self.assertIn(word, r["reason"])

    def test_the_players_choice_wins_and_says_what_is_lacking(self):
        self.assertEqual(self.craft("--role", "女法师", "--prefer", "old")["route"], "old")
        r = self.craft("--role", "女枪手", "--prefer", "new", STUB_GPU="insufficient", STUB_JOB="partial")
        self.assertEqual((r["route"], r["trial"], len(r["warnings"])), ("new", True, 2))

    def test_missing_models_need_the_players_consent(self):
        r = self.craft("--role", "女法师", STUB_MISSING="1")
        self.assertTrue(r["needs_consent"])
        self.assertIn("35.1GB", r["reason"])

    def test_no_toolkit_is_an_ordinary_answer(self):
        r = self.craft("--role", "女法师", DNFMODEL_CRAFT_KIT="none")
        self.assertEqual((r["ok"], r["route"], r["toolkit"]["found"]), (True, "old", False))
        self.assertIn("尚未发布", r["toolkit"]["note"])
        self.assertNotIn("http", json.dumps(r))

    def test_broken_or_old_toolkit_falls_back(self):
        r = self.craft("--role", "女法师", STUB_BROKEN="1")
        self.assertEqual(r["route"], "old")
        (self.kit / "引擎" / "judge.py").unlink()
        self.assertIn("太旧", self.craft("--role", "女法师")["reason"])

    def test_existing_projects_keep_their_own_way(self):
        self.run_cli("workspace")
        registry = self.work / "design" / "projects.json"
        rows = json.loads(registry.read_text("utf-8-sig"))
        rows["projects"].append(dict(id="red", name="女法师改小红", current="red", designs=["red"]))
        registry.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
        for name in ("red", "小红"):
            r = self.craft("--role", "女法师", "--name", name)
            self.assertEqual((r["route"], r["project"]), ("old", "red"))
        rows["projects"].append(dict(id="pal", name="女法师改旧友", current="pal", designs=["pal"]))
        registry.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
        both = self.craft("--name", "旧友")
        self.assertEqual((both["ambiguous"], both["project"], both["tell_player"]), (True, "pal", True))
        self.assertFalse(self.craft("--name", "pal")["ambiguous"])
        self.assertEqual(self.craft("--name", "旧友", "--prefer", "new")["project"], "旧友")
        rows["projects"].pop()
        registry.write_text(json.dumps(rows, ensure_ascii=False), "utf-8")
        r = self.craft("--name", "小红", "--prefer", "new")
        self.assertEqual(r["route"], "new")
        self.assertIn("旧工程不动", r["warnings"][0])
        r = self.craft("--name", "旧友", STUB_GPU="insufficient")
        self.assertEqual((r["route"], r["project"]), ("new", "旧友"))

    def test_place_is_kept_in_the_workspace(self):
        env = {k: v for k, v in self.env.items() if k != "DNFMODEL_CRAFT_KIT"}
        r = json.loads(self.run_cli("craft", "--set", str(self.kit), "--json", env=env).stdout)
        self.assertEqual(r["toolkit"]["source"], "registered")
        self.assertEqual(json.loads(self.config.read_text("utf-8")), dict(schema=1, toolkit=str(self.kit.resolve())))
        before = self.config.read_bytes()
        bad = self.run_cli("craft", "--set", str(self.base), "--json", env=env, ok=False)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(self.config.read_bytes(), before)
        (self.kit / "新工艺.py").unlink()
        r = json.loads(self.run_cli("craft", "--json", env=env).stdout)
        self.assertIn("登记的位置找不到", r["warnings"][0])
        self.run_cli("craft", "--forget", env=env)
        self.assertFalse(self.config.exists())


class Docs(unittest.TestCase):
    def test_skill_routes_and_keeps_consent_with_the_player(self):
        skill = (ROOT / "skills/dnfmodel/SKILL.md").read_text("utf-8")
        self.assertIn("references/video-craft.md", skill)
        self.assertIn("必须由玩家本人同意", skill)
        doc = (ROOT / "skills/dnfmodel/references/video-craft.md").read_text("utf-8")
        for word in ("同意下载", "挑定妆图", "看试录", "验收成品", "尚未发布"):
            self.assertIn(word, doc)
        self.assertNotIn("http", doc)


if __name__ == "__main__":
    unittest.main()
