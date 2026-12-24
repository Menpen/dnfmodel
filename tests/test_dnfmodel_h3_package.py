"""The new-workflow program (skills/dnfmodel/h3) as players get it: what ships and what must not, the same files under their
Chinese names after npm, the launcher and git, and a player's own files in that folder surviving every launcher command.

No game, network or paid service is needed. Everything is written to temporary folders, with a fake user profile.
"""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

try:
    from tests.test_dnfmodel_package import GIT, HAS_NPM, NODE, ROOT, SKILL, builder, npm
except ImportError:  # run from inside tests/
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_dnfmodel_package import GIT, HAS_NPM, NODE, ROOT, SKILL, builder, npm

H3 = SKILL / "h3"
# What the program's own Python (引擎/安装/依赖锁定.txt) and ComfyUI bring. The other two are only in a function of a file taken
# from the patch kit that this program does not call.
THIRD_PARTY = {"av", "comfy", "numpy", "PIL", "scipy", "sklearn", "torch"}
KIT_ONLY = {"引擎/dnf/kit/grip_check.py": {"dnfmodel", "workbench"}}


def program():
    """{path below h3/: Path} of the program as it is on disk now."""
    return {rel[3:]: path for rel, path in builder.skill_files() if rel.startswith("h3/")}


def contents(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}


class Rules(unittest.TestCase):
    def test_only_code_data_and_handbooks_ship(self):
        for rel in ("新工艺.py", "新工艺.cmd", "LICENSE", "手册/01_定妆.md", "职业库/女法师/资料.json", "引擎/打包/page_template.html"):
            self.assertIsNone(builder.h3_refusal(rel, 1000), rel)
            self.assertTrue(builder.hand_written("h3/" + rel), rel)
        for rel in ("配置.json", "进度.md", "将上传文件清单.txt", "工作区/角色配置/甲/角色.json", "运行环境/ComfyUI/main.py", "角色/甲/角色.json",
                    "额外内容/视频.py", "引擎/额外/额外命令.py", "职业库/女法师/额外内容.json", "引擎/模板/样图.png", "引擎/模型.safetensors",
                    "引擎/安装/h3.gguf.part", "职业库/女法师/素体.npk", "引擎/缓存.npy"):
            self.assertTrue(builder.h3_refusal(rel), rel)
            self.assertFalse(builder.hand_written("h3/" + rel), rel)
        self.assertIn("太大", builder.h3_refusal("引擎/表.json", 2_000_000))

    def test_paths_mail_keys_and_pictures_are_found(self):
        for text in (r"D:\工具\ComfyUI", "放在 E:/games/dnf 里", '"X:\\\\a\\\\b"', "/home/someone/x", "me@example.com", "sk-" + "a1" * 12,
                     'token = "' + "f" * 20 + '"', "data:image/png;base64," + "A" * 120):
            self.assertTrue(builder.content_problems("h3/a.md", text.encode()), text)
        for text in ("https://github.com/x/y", "配置.json 里填 ComfyUI 的位置", "比例 16:9", "在 C:/Windows/Fonts 里找字体", "p = c@np.array(m)", "sha256:" + "0" * 64):
            self.assertEqual(builder.content_problems("h3/a.md", text.encode()), [], text)
        with mock.patch.dict(os.environ, COMPUTERNAME="DESKTOP-甲1"):
            self.assertIn("电脑名", builder.content_problems("h3/a.md", "在 desktop-甲1 上跑过".encode())[0])

    def test_character_names_are_found_and_replaced(self):
        self.assertGreater(len(builder.NAMES), 40)
        listed = {builder.name_key("测试甲"): ("某角色", "sample"), builder.name_key("testa"): ("某角色", "sample"), builder.name_key("乙乙丙"): None}
        builder._names_in_word.cache_clear()
        self.addCleanup(builder._names_in_word.cache_clear)
        with mock.patch.object(builder, "NAMES", listed):
            for text in ("女法师改测试甲，第二版", "isTesta", "TESTA_v02", "a/testa_blue/x.json", "和乙乙丙一样"):
                self.assertEqual(len(builder.content_problems("references/a.md", text.encode())), 1, text)
            self.assertEqual(builder.content_problems("references/a.md", "测试 甲、testable、乙丙".encode()), [])
            self.assertEqual(builder.anonymous("测试甲和 Testa，乙乙丙"), "某角色和 某角色，乙乙丙")
            self.assertEqual(builder.anonymous("TESTA = isTesta('testa_x')", code=True), "SAMPLE = isSample('sample_x')")

    def test_line_endings_and_version_are_those_of_the_package(self):
        self.assertEqual(builder.as_shipped("h3/a.py", b"a\r\nb\n"), b"a\nb\n")
        self.assertEqual(builder.as_shipped("h3/a.cmd", b"a\r\nb\n"), b"a\r\nb\r\n")
        with mock.patch.object(builder, "version", lambda: "9.8.7"):
            self.assertEqual(builder.as_shipped("h3/引擎/版本.txt", b"0.6.0\r\n"), b"9.8.7\n")
            self.assertIn("版本号不对", builder.content_problems("h3/引擎/版本.txt", b"0.6.0\n")[0])


class Program(unittest.TestCase):
    def test_nothing_private_named_or_extra_is_in_it(self):
        problems = [p for p in builder.tree_problems() if p.startswith("h3/")]
        self.assertEqual(problems, [], f"\n{len(problems)} 处：\n" + "\n".join(problems[:60]))
        extra = [rel for rel, path in program().items() if re.search("额外内容|额外命令", path.read_text("utf-8-sig"))]
        self.assertEqual(extra, [], "extra content is not part of this edition")

    def test_every_import_is_there(self):
        sources = {rel: path for rel, path in program().items() if rel.endswith(".py")}
        own = {Path(rel).stem for rel in sources} | {Path(rel).parent.name for rel in sources if rel.endswith("__init__.py")}
        missing = []
        for rel, path in sources.items():
            for node in ast.walk(ast.parse(path.read_text("utf-8-sig"), filename=rel)):
                names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                         else [node.module] if isinstance(node, ast.ImportFrom) and not node.level else [])
                missing += [f"{rel}:{node.lineno} {n}" for n in names
                            if n.split(".")[0] not in own | THIRD_PARTY | sys.stdlib_module_names | KIT_ONLY.get(rel, set())]
        self.assertEqual(missing, [])

    def test_the_batch_file_finds_what_it_starts(self):
        for rel, path in program().items():
            if rel.endswith(".cmd"):
                for name in re.findall(r"%~dp0([^\s\"*%]+)", path.read_text("utf-8-sig")):
                    self.assertTrue((path.parent / name.replace("\\", "/")).is_file(), f"{rel} 要用 {name}，但没有这个文件")

    def test_every_list_knows_the_same_files(self):
        """The builder, the launcher, npm and git each have to tell the program from the player's files."""
        launcher = (SKILL / "bin/dnfmodel.cjs").read_text("utf-8")
        listed = set(re.findall(r'"([^"]+)"', re.search(r"H3_PROGRAM = new Set\(\[(.+?)\]\)", launcher, re.S)[1]))
        self.assertLessEqual({rel.split("/")[0] for rel in program() if builder.h3_refusal(rel) is None}, listed)
        self.assertFalse(listed & set(builder.H3_PLAYER))
        packed = json.loads((ROOT / "package.json").read_text("utf-8"))["files"]
        ignored = (ROOT / ".gitignore").read_text("utf-8").splitlines()
        for name in builder.H3_PLAYER:
            self.assertIn(f"!skills/dnfmodel/h3/{name}", [n.rstrip("/") for n in packed])
            self.assertIn(f"/skills/dnfmodel/h3/{name}", [n.rstrip("/") for n in ignored])


class Installs(unittest.TestCase):
    """One package made from this checkout, installed by npm the way npx does it."""

    @classmethod
    def setUpClass(cls):
        if not HAS_NPM:
            raise unittest.SkipTest("Node.js and npm not installed")
        temp = tempfile.TemporaryDirectory(prefix="dnfmodel 新工艺 ", ignore_cleanup_errors=True)
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        cls.repo = cls.base / "源码 副本"
        shutil.copytree(SKILL, cls.repo / "skills/dnfmodel", ignore=shutil.ignore_patterns("__pycache__", "*.pyc", *builder.H3_PLAYER))
        for name in ("package.json", "README.md", "LICENSE", ".gitattributes"):
            shutil.copy2(ROOT / name, cls.repo / name)
        h3 = cls.repo / "skills/dnfmodel/h3"
        cls.expected = {rel: builder.as_shipped("h3/" + rel, data) for rel, data in contents(h3).items()}
        for rel, data in cls.expected.items():
            (h3 / rel).write_bytes(data)

    def profile(self):
        """A fake user profile, the launcher's environment for it, and the two installed copies."""
        home = Path(tempfile.mkdtemp(prefix="玩家 ", dir=self.base))
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "PYTHONPATH", "PATCH_ID", "XGY_HOME")}
        env.update(USERPROFILE=str(home), HOME=str(home), DNFMODEL_STATE=str(home / "state"), DNFMODEL_HOME=str(home / "工作区"),
                   DNFMODEL_PYTHON=sys.executable, npm_config_cache=str(self.base / "npm cache"), npm_config_update_notifier="false")
        return env, home / "state", home / ".agents/skills/dnfmodel", home / ".claude/skills/dnfmodel"

    def launch(self, skill, env, *args, ok=True, cwd=None):
        r = subprocess.run([NODE, str(skill / "bin/dnfmodel.cjs"), *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, cwd=cwd or self.base, timeout=300)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def build(self, version, note=""):
        """A copy of the skill that calls itself another version."""
        copy = Path(tempfile.mkdtemp(prefix="构建 ", dir=self.base)) / "dnfmodel"
        shutil.copytree(self.repo / "skills/dnfmodel", copy)
        (copy / "runtime/VERSION").write_text(version + "\n", "utf-8")
        (copy / "h3/手册/00_总流程.md").write_text(f"# {version}{note}\n", "utf-8")
        return copy

    def test_npm_and_setup_keep_every_file(self):
        env, _, codex, claude = self.profile()
        h3 = self.repo / "skills/dnfmodel/h3"
        mine = [h3 / "配置.json", h3 / "工作区/角色配置/甲/角色.json", h3 / "运行环境/模型/x.txt"]
        for path in mine:  # even packed without the prepack check, a player's files stay out
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}", "utf-8")
        try:
            r = npm("pack", "--ignore-scripts", "--pack-destination", str(self.base), cwd=self.repo, env=env)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        finally:
            for path in mine:
                path.unlink()
        for name in ("工作区", "运行环境"):
            shutil.rmtree(h3 / name)
        package = next(self.base.glob("dnfmodel-*.tgz"))
        npx = self.base / "npx 缓存"
        npx.mkdir()
        r = npm("install", "--offline", "--no-audit", "--no-fund", "--prefix", str(npx), str(package), cwd=npx, env=env)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        skill = npx / "node_modules/dnfmodel/skills/dnfmodel"
        self.assertEqual(contents(skill / "h3"), self.expected)
        self.launch(skill, env, "setup", "--agent", "all", "--no-python")
        self.assertEqual(contents(codex / "h3"), self.expected)
        self.assertEqual(contents(claude / "h3"), self.expected)
        self.assertIn("已是", self.launch(skill, env, "setup", "--agent", "codex", "--no-python").stderr)
        # The installed copy starts the program that came with it, and running it writes nothing into the skill.
        said = self.launch(codex, dict(env, DNFMODEL_CRAFT_KIT=str(self.base / "数据")), "h3", "职业").stdout
        self.assertIn("女法师", said)
        self.assertEqual(contents(codex / "h3"), self.expected)

    @unittest.skipUnless(GIT, "Git not installed")
    def test_git_clone_keeps_every_file(self):
        """The way `npx skills add` fetches it, on a computer that asks git for CRLF."""
        source, clone = self.base / "仓库", self.base / "克隆"
        shutil.copytree(self.repo, source)
        for rel in self.expected:  # committed from a Windows editor
            path = source / "skills/dnfmodel/h3" / rel
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        git = [GIT, "-c", "core.autocrlf=true", "-c", "core.safecrlf=false", "-c", "user.name=t", "-c", "user.email=t@localhost",
               "-c", "commit.gpgsign=false"]
        # On Windows patch.dict(os.environ) can drop empty Git config values from the inherited process
        # environment. Passing the Python mapping preserves those values even after another test restores it.
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "--no-verify", "-m", "test"]):
            r = subprocess.run([*git, *args], env=os.environ.copy(), cwd=source, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([*git, "clone", "-q", str(source), str(clone)], env=os.environ.copy(), cwd=self.base, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(contents(clone / "skills/dnfmodel/h3"), self.expected)
        for name in builder.ROOT_FILES:
            self.assertEqual((clone / name).read_bytes(), (self.repo / name).read_bytes().replace(b"\r\n", b"\n"), name)

    def test_backup_rollback_and_uninstall_carry_the_program(self):
        env, state, codex, _ = self.profile()
        old, new = self.build("0.7.1"), self.build("0.7.2")
        (old / "h3/引擎/以前的.py").write_text("x = 1\n", "utf-8")
        self.launch(old, env, "setup", "--agent", "codex", "--no-python")
        self.launch(new, env, "setup", "--agent", "codex", "--no-python")
        self.assertEqual(contents(codex / "h3"), contents(new / "h3"), "nothing of the old program is left")
        backup, = (state / "skill-backups").iterdir()
        self.assertEqual(contents(backup / "h3"), contents(old / "h3"))
        self.launch(codex, env, "rollback", "--agent", "codex")
        self.assertEqual(contents(codex / "h3"), contents(old / "h3"))
        self.launch(codex, env, "uninstall", "--agent", "codex", cwd=codex / "bin")
        self.assertEqual(list(codex.parent.iterdir()), [])

    @unittest.skipUnless(os.name == "nt", "only Windows locks a folder in use")
    def test_a_folder_in_use_is_left_whole(self):
        """Windows does not delete a folder a program stands in; the files in it would be gone all the same."""
        env, _, codex, _ = self.profile()
        old, new = self.build("0.7.1"), self.build("0.7.2")
        self.launch(old, env, "setup", "--agent", "codex", "--no-python")
        before = contents(codex)
        busy = subprocess.Popen([sys.executable, "-c", "input()"], cwd=codex / "h3", stdin=subprocess.PIPE)
        try:
            for command in (["setup", "--agent", "codex", "--no-python"], ["uninstall", "--agent", "codex"]):
                r = self.launch(new, env, *command, ok=False)
                self.assertEqual(r.returncode, 3, r.stderr)
                self.assertIn("什么都没改", r.stderr)
                self.assertEqual(contents(codex), before)
                self.assertEqual([p.name for p in codex.parent.iterdir()], ["dnfmodel"])
        finally:
            busy.communicate(b"\n")
        self.launch(new, env, "setup", "--agent", "codex", "--no-python")
        self.assertEqual(contents(codex / "h3"), contents(new / "h3"))

    def test_a_players_own_files_survive_every_command(self):
        env, state, codex, _ = self.profile()
        first, second = self.build("0.7.1"), self.build("0.7.2")
        self.launch(first, env, "setup", "--agent", "codex", "--no-python")
        mine = {"配置.json": '{"端口": 8288}', "工作区/角色配置/我的角色/角色.json": "{}", "运行环境/模型/大文件.bin": "x" * 100, "我放的笔记.txt": "记"}
        for rel, text in mine.items():
            (codex / "h3" / rel).parent.mkdir(parents=True, exist_ok=True)
            (codex / "h3" / rel).write_text(text, "utf-8")

        def check(version):
            now = contents(codex / "h3")
            for rel, text in mine.items():
                self.assertEqual(now.pop(rel, b"").decode("utf-8"), text, rel)
            self.assertEqual(now, contents(version / "h3") if version else {})
            for folder in (state / "skill-backups").iterdir():
                self.assertFalse(set(mine) & set(contents(folder / "h3")), "never copied into a backup")

        self.launch(codex, env, "where")
        check(first)
        self.assertIn("已是", self.launch(first, env, "setup", "--agent", "codex", "--no-python").stderr, "they are not a change of the program")
        self.launch(second, env, "setup", "--agent", "codex", "--no-python")
        check(second)
        self.launch(second, env, "rollback", "--agent", "codex")
        check(first)
        said = self.launch(second, env, "uninstall", "--agent", "codex", "--purge-runtime").stderr
        self.assertIn("没有删", said)
        self.assertIn(str(codex / "h3" / "工作区"), said)
        self.assertEqual([p.name for p in codex.iterdir()], ["h3"])
        check(None)
        self.assertIn("没有安装", self.launch(second, env, "uninstall", "--agent", "codex").stderr)
        self.launch(second, env, "setup", "--agent", "codex", "--no-python")
        check(second)

    def test_a_version_without_the_program_does_not_get_a_players_files(self):
        """Its launcher takes everything in the skill folder for its own: it would copy the files on every run and delete them."""
        env, _, codex, _ = self.profile()
        old, new = self.build("0.5.0"), self.build("0.7.2")
        shutil.rmtree(old / "h3")
        self.launch(old, env, "setup", "--agent", "codex", "--no-python")
        self.launch(new, env, "setup", "--agent", "codex", "--no-python")
        (codex / "h3/配置.json").write_text("{}", "utf-8")
        r = self.launch(new, env, "rollback", "--agent", "codex", ok=False)
        self.assertEqual(r.returncode, 3)
        self.assertIn("请先把它们移到别处", r.stderr)
        self.assertEqual((codex / "runtime/VERSION").read_text("utf-8").strip(), "0.7.2")
        (codex / "h3/配置.json").unlink()
        self.launch(new, env, "rollback", "--agent", "codex")
        self.assertFalse((codex / "h3").exists())


if __name__ == "__main__":
    unittest.main()
