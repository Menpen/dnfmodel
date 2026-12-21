"""Freeze full-body projects into a new portable workspace and separate player packages.

Only a staging copy is reduced. The editable originals and their issue logs are
never modified. Subprocesses open the copy as a normal dnfmodel workspace.
"""
from __future__ import annotations

import itertools
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

from .common import (UserError, emit, env, now, out_dir, patch_data, project,
                     read_json, sha256, valid_id, write_json)

META = "seal.json"
WORKSPACE = "工程"
DELIVERY = "交付"


def _require(ok, message):
    if not ok:
        raise UserError(message)


def _under(root, name):
    """Resolve only canonical relative files. Never follow a junction out of the archive."""
    path = PureWindowsPath(name)
    _require(path.parts and not path.drive and not path.root and ".." not in path.parts
             and all(not p.endswith((" ", ".")) and ":" not in p for p in path.parts),
             f"无效相对路径 {name}")
    root = root.resolve()
    result = root.joinpath(*path.parts)
    _require(result.resolve() == result, f"封版不接受链接或重定向的路径 {name}")
    return result


def _rel(path):
    try:
        name = path.absolute().relative_to(env.WORK.absolute()).as_posix()
    except ValueError as exc:
        raise UserError(f"文件位于工作区以外 {path.name}") from exc
    _under(env.WORK, name)
    return name


def _copy(source, target):
    _require(source.is_file(), f"缺少封版文件 {source.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        _require(sha256(target) == sha256(source), f"文件重名且内容不同 {target.name}")
        return
    shutil.copyfile(source, target)


def _select_sources(design, data, out, keep):
    """Prefer explicit provenance; never guess from the newest sheet in a directory."""
    from . import plan
    folder = env.DESIGN / design
    final = read_json(folder / "final_sources.json", {})
    placements = {}
    for record in sorted((folder / "sheets").glob("*/placement.json")):
        for item in read_json(record).get("imports", []):
            if item.get("dry_run") or not item.get("source_copy"):
                continue
            for f in item.get("frames", []):
                if f.get("sha"):
                    placements[f["slot"], f["sha"]] = (record, item)
    frames, checked, used = {}, {}, {}
    for i in range(data["frames"]):
        key = str(i + 1)
        path = out / "native_frames" / f"{i:04d}.png"
        keep(path)
        digest = sha256(path)
        frame = dict(sha256=digest, bound=False, signature=plan.frame_sha(design, data, i))
        source = final.get(key, {})
        match = placements.get((i, frame["signature"]))
        if source.get("sha256") == digest and source.get("source"):
            if not source.get("signature") or source["signature"] == frame["signature"]:
                frame.update({k: source[k] for k in ("source", "source_sha256", "scale", "offset") if k in source})
        if match:
            record, item = match
            if not frame.get("source") or frame["source"] == item["source_copy"]:
                used.setdefault(record, []).append(item)
                frame.update(source=item["source_copy"], source_sha256=item.get("source_sha256"), bound=True)
        if frame.get("source"):
            name = frame["source"]
            src = _under(env.WORK, name)
            _require(src.is_relative_to(folder.resolve()), f"第 {key} 帧的原稿不在当前设计内")
            if src not in checked:
                _require(src.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"), "请核对原稿文件格式")
                keep(src)
                checked[src] = sha256(src)
            _require(not frame.get("source_sha256") or frame["source_sha256"] == checked[src],
                     f"{design} 第 {key} 帧来源摘要不一致")
            frame.update(source_sha256=checked[src], source=_rel(src))
        frames[key] = frame
    return frames, used


def _collect(row, dest):
    from . import history, plan
    pid = row["id"]
    design = row.get("current") or next(iter(row.get("designs", [])), "")
    _require(valid_id(design), f"{pid} 没有有效的当前设计")
    folder = _under(env.DESIGN, design)
    data = patch_data(design)
    _require(data and isinstance(data.get("frames"), int) and data["frames"] > 0, f"{pid} 缺失帧数")
    _require(not history.pending_restores(pid) and not plan.import_in_progress(design),
             f"{pid} 有未完成的恢复或导入，先运行 resume")
    out = out_dir(design, data)
    # Absolute or parent-relative output names could redirect writes from the child back into the source.
    _require(out == _under(env.OUTPUT, data.get("out") or out.name) and out.parent == env.OUTPUT,
             f"{pid} 需要独立的相对输出目录")
    _rel(out)
    layers = read_json(folder / "workbench/frame_edit.json", {}).get("layers")
    if layers:
        layer_dir = _under(env.WORK, layers)
        _require(layer_dir.relative_to(env.WORK.resolve()).parts[0].lower() in ("ref", "design", "output", "materials"),
                 "工作台图层必须位于项目素材或输出目录")
    name = f"{data['npk_stem']}_v{int(data['version']):02d}.NPK"
    _require(PureWindowsPath(name).name == name, "补丁文件名无效")
    npk = out / name
    _require(npk.is_file(), f"{pid} 缺少成品 NPK，请先导出")
    mat = _under(env.MATERIALS, data.get("materials") or design + "_source")
    def keep(file):
        _copy(file, dest / _rel(file))

    # Keep the final images, editing instructions, review evidence and actual sources.
    # No prior packages, discarded variants, temporary boards, game config or credentials.
    for part in ("patch.json", "clips.json", "brief.json", "production.json", "stage.json",
                 "visual_bible.md", "bible.json", "segments_auto.json", "history.jsonl"):
        if (folder / part).is_file():
            keep(folder / part)
    for part in ("refs", "baseline", "workbench", "motion"):
        for f, rel in history._walk(folder / part):
            if f.suffix.lower() in (".json", ".jsonl", ".png", ".jpg", ".jpeg", ".webp", ".md", ".txt"):
                keep(f)
    for f in folder.glob("front.*"):
        if f.is_file():
            keep(f)
    ref = (data.get("character") or {}).get("reference_image")
    if ref and not ref.startswith("TODO"):
        reference = Path(ref)
        if not reference.is_absolute():
            reference = _under(env.WORK, ref)
        if reference.is_file():
            # Do not leave an absolute reference into the old workspace.
            rel = _rel(reference)
            _require(reference.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp") and
                     not any(part.startswith(".") for part in Path(rel).parts), "封版只接受工作区内的角色参考图片")
            keep(reference)
            data["character"]["reference_image"] = rel
            write_json(dest / _rel(folder) / "patch.json", data)
        else:
            raise UserError(f"{pid} 的角色参考图已丢失，请先恢复原图")
    for prefix, tree in history._roots(design, data, raw=False):
        if prefix not in ("design/", "output/native_frames/"):
            for f, rel in history._walk(tree):
                keep(f)
    for i in range(data["frames"]):
        keep(mat / "reference_composite" / "frames" / f"{i:04d}.png")
    for part in ("reference_composite/reference.json", "pilot/index.json"):
        if (mat / part).is_file():
            keep(mat / part)
    for path in (npk, out / "validation.json", out / "安装说明.txt", out / "preview/hero_compare.gif"):
        if path.is_file():
            keep(path)
    frames, used = _select_sources(design, data, out, keep)
    write_json(dest / _rel(folder) / "final_sources.json", frames)
    for record, items in used.items():
        write_json(dest / _rel(record), {"imports": list({id(x): x for x in items}.values())})
    return dict(row, current=design, designs=[design], npk=[data["npk_stem"]])


def _readback(design, data, npk):
    """Check actual package pixels and all entry names, also for older builds with stale npk_frames.json."""
    from PIL import Image
    from dnf_resources import ImgArchive, read_npk
    from . import plan
    rows = read_npk(npk)
    paths = {r["path"].replace("\\", "/").casefold() for r in rows}
    _require(len(paths) == len(rows) and rows, f"{npk.name} 包内重名或无资源")
    target = f"sprite/character/{data['class']}/{data['equipment']}/avatar/{data['body']}.img".casefold()
    skin = next((r for r in rows if r["path"].replace("\\", "/").casefold() == target), None)
    _require(skin and skin["frame_count"] == data["frames"], f"{design} 身体路径或帧数不匹配")
    with npk.open("rb") as f:
        f.seek(skin["offset"])
        body = ImgArchive(f.read(skin["length"]))
    _require(plan.drawn(design, data) == set(range(data["frames"])), f"{design} 成品存在缺帧或空帧")
    size = int(data.get("canvas", 500))
    for i in range(data["frames"]):
        info = body.resolve(i)
        decoded = Image.new("RGBA", (size, size))
        decoded.paste(body.image(i), (info["x"], info["y"]))
        expected = plan.frame_image(design, data, i)
        _require(decoded == expected or _visible_equal(decoded, expected), f"{design} 第 {i+1} 帧与 NPK 回读不符，请重新导出")
    return paths


def _visible_equal(decoded, expected):
    """Ignore RGB bytes only under zero alpha, as the original builder does."""
    from PIL import ImageChops
    if not expected or expected.size != decoded.size:
        return False
    delta = ImageChops.difference(decoded, expected)
    if delta.getchannel("A").getbbox():
        return False
    mask = expected.getchannel("A").point(lambda a: 255 if a else 0)
    return not any(ImageChops.darker(delta.getchannel(c), mask).getbbox() for c in "RGB")

def _finish(accepted, game_ok):
    """Runs inside the reduced workspace so snapshots and status have no dependencies on the source."""
    from . import baseline, history, plan, stage
    from .common import append_jsonl, projects
    entries, resources = [], {}
    dest = env.WORK.parent / DELIVERY
    for row in projects():
        design, pid = row["current"], row["id"]
        data = patch_data(design)
        out = out_dir(design, data)
        _require(out.parent == env.OUTPUT and out == _under(env.OUTPUT, out.name), "封版副本输出越界")
        npk = out / f"{data['npk_stem']}_v{int(data['version']):02d}.NPK"
        digest = sha256(npk)
        report = read_json(out / "validation.json", {})
        _require(report.get("sha256") == digest and report.get("frames") == data["frames"]
                 and report.get("decoded_frames_match_rendered_pngs") is True,
                 f"{pid} 原打包校验与 NPK 不一致，请先重新导出")
        baseline.context(pid, history=True)
        resources[pid] = _readback(design, data, npk)
        sources = read_json(env.DESIGN / design / "final_sources.json")
        _require(all(sources[str(i+1)]["signature"] == plan.frame_sha(design, data, i) and
                     sources[str(i+1)]["sha256"] == sha256(out / "native_frames" / f"{i:04d}.png")
                     for i in range(data["frames"])), f"{pid} 复制期间画面变化，请结束编辑后重试")
        for src in {v["source"]: v["source_sha256"] for v in sources.values() if v.get("source")}.items():
            _require(sha256(_under(env.WORK, src[0])) == src[1], f"{pid} 原稿在封版中发生变化")
        # The report in a portable workspace should not point at the old game or a temporary path.
        report.update(package=_rel(npk), game_runtime_validated=False)
        for source in report.get("source_packages", []):
            if isinstance(source, dict) and source.get("path"):
                source["path"] = PureWindowsPath(source["path"]).name
        write_json(out / "validation.json", report)
        (out / (npk.name + ".sha256")).write_text(digest + "  " + npk.name + "\n", "utf8")
        frame_digest = stage.frames_digest(design, data)
        write_json(out / "npk_frames.json", dict(sha256=digest, frames_digest=frame_digest,
                   frames={str(int(n)-1): v["signature"] for n, v in sources.items()}))
        append_jsonl(env.DESIGN / design / "exports.jsonl", dict(
            op="export", folder=_rel(out), npk=npk.name, sha256=digest, label="封版回读", frames_digest=frame_digest))
        snap = history.snapshot(pid, "封版", quiet=True)
        item = dict(id=pid, design=design, name=row.get("name", pid), frames=data["frames"],
                    package=npk.name, sha256=digest, frames_digest=frame_digest,
                    original_frames=data["frames"], source_images=sum(bool(f.get("source")) for f in sources.values()),
                    source_bound=sum(bool(f.get("bound")) for f in sources.values()),
                    resources=len(resources[pid]), snapshot=snap["path"], appearance=accepted or None,
                    offline_readback=True, in_game=pid in game_ok, created=now())
        write_json(env.DESIGN / design / "sealed.json", item)
        entries.append(item)
    return _packages(entries, resources, dest)


def _packages(entries, resources, dest):
    dest.mkdir(parents=True, exist_ok=True)
    conflicts = []
    for a, b in itertools.combinations(entries, 2):
        common = resources[a["id"]] & resources[b["id"]]
        duplicate = a["package"].casefold() == b["package"].casefold()
        if common or duplicate:
            conflicts.append(dict(pair=[a["id"], b["id"]], duplicate_name=duplicate,
                                  overlap=len(common), examples=sorted(common)[:3]))
    # First project wins ties in the default set. Never put mutually exclusive files in the same installable ZIP.
    default, alternates = [], []
    for row in entries:
        clash = [p for p in default if any({row["id"], p["id"]} == set(c["pair"]) for c in conflicts)]
        (alternates if clash else default).append(row)
    def bundle(items, filename):
        with zipfile.ZipFile(dest / filename, "x", zipfile.ZIP_DEFLATED) as z:
            for item in items:
                path = out_dir(item["design"]) / item["package"]
                z.write(path, item["package"])
        with zipfile.ZipFile(dest / filename) as z:
            import hashlib
            for item in items:
                with z.open(item["package"]) as f:
                    _require(hashlib.file_digest(f, "sha256").hexdigest() == item["sha256"], "合集回读不一致")
    bundle(default, "可共存合集.zip")
    for item in alternates:
        bundle([item], "替换_" + item["id"] + ".zip")
    lines = ["退出游戏后将可共存合集里的 NPK 放入 ImagePacks2。卸载时只移除本次放入的同名文件。",
             "选用替换包前，请移除与它互斥的补丁。下列清单只比较本次封版中的文件。",
             "离线逐帧回读通过。实机效果以玩家实际确认为准。", ""]
    labels = {r["id"]: f"{r['name']}（{r['package']}）" for r in entries}
    lines += ["合集包含"] + [labels[r["id"]] for r in default] + ["", "替换包"]
    lines += ["替换_" + r["id"] + ".zip  " + labels[r["id"]] for r in alternates] or ["无"]
    lines += ["", "互斥清单"]
    for clash in conflicts:
        a, b = clash["pair"]
        lines.append(labels[a] + " 与 " + labels[b] + f" 不能共存，重叠资源 {clash['overlap']} 项"
                     + ("，文件同名" if clash["duplicate_name"] else ""))
    (dest / "安装与互斥说明.txt").write_text("\n".join(lines), "utf-8-sig")
    write_json(dest / "冲突检查.json", conflicts)
    return dict(projects=entries, conflicts=conflicts, default=[r["id"] for r in default],
                alternates=[r["id"] for r in alternates])


def _child(work, accepted, game_ok):
    # Import from the running skill, never from a project supplied by a player.
    source = """import sys,json
sys.path.insert(0,sys.argv[1])
from dnfmodel.seal import _finish, UserError
try:
    print(json.dumps(_finish(**json.load(sys.stdin)), ensure_ascii=False))
except (UserError, OSError, ValueError, KeyError, AssertionError) as exc:
    sys.exit(str(exc) or type(exc).__name__)
"""
    result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", source, str(env.HERE)],
                            cwd=env.HERE, env=dict(os.environ, DNFMODEL_HOME=str(work)),
                            input=json.dumps(dict(accepted=accepted, game_ok=game_ok)), text=True,
                            capture_output=True, encoding="utf8")
    _require(result.returncode == 0, "封版未完成，源工程不变。\n" + result.stderr[-1200:])
    return json.loads(result.stdout)


def _paths(root):
    for f in sorted(root.rglob("*")):
        name = f.relative_to(root).as_posix()
        if f.is_file() and name not in (META, META + ".sha256") and not name.startswith(WORKSPACE + "/.local/"):
            yield f, name


def _summary(root, manifest):
    return dict(ok=True, folder=str(root), workspace=str(root / WORKSPACE), files=len(manifest["files"]),
                **{k: manifest[k] for k in ("projects", "conflicts", "default", "alternates")})


def _verify(root):
    root = Path(root).expanduser().resolve()
    _require((root / META).is_file() and (root / (META + ".sha256")).is_file(), "未找到完整的封版清单")
    _require(sha256(root / META) == (root / (META + ".sha256")).read_text("ascii").strip(), "封版清单摘要不一致")
    m = read_json(root / META)
    _require(isinstance(m, dict) and m.get("schema") == 1 and m.get("projects") and isinstance(m.get("files"), dict)
             and m["files"] and all(key in m for key in ("default", "conflicts", "alternates")), "封版清单无效")
    for name, digest in m["files"].items():
        f = _under(root, name)
        _require(f.is_file() and sha256(f) == digest, f"封版文件缺失或内容改变 {name}")
    extra = [name for f, name in _paths(root) if name not in m["files"]]
    _require(not extra, f"封版中出现额外文件 {extra[:3]}")
    return m


def verify(root):
    root = Path(root).expanduser().resolve()
    return _summary(root, _verify(root))


def _publish(target, build):
    """Publish only a verified tree. TemporaryDirectory removes our staging files on failure."""
    dest = Path(target).expanduser().absolute()
    _require(not dest.exists() and not dest.is_symlink(), "封版目标已存在，请指定一个新目录")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".dnf-seal-") as tmp:
        root = Path(tmp) / "release"
        root.mkdir()
        build(root)
        manifest = _verify(root)
        _require(not dest.exists(), "目标在封版期间已建立，请指定新目录")
        root.rename(dest)
    return _summary(dest, manifest)


def create(ids, target, accepted="", game_ok=()):
    ids, game_ok = list(ids), list(game_ok)
    _require(ids and all(valid_id(p) for p in ids) and len({p.lower() for p in ids}) == len(ids), "请指定不重复的工程 ID")
    _require(set(game_ok) <= set(ids), "实机确认只能记录本次封版中的工程")
    _require(not any(Path(target).expanduser().resolve().is_relative_to(p.resolve())
                     for p in (env.DESIGN, env.OUTPUT, env.MATERIALS, env.BACKUPS)), "封版目录不能放在工程数据内")
    def build(root):
        work = root / WORKSPACE
        env.ensure_workspace(work)
        rows = [_collect(project(pid), work) for pid in ids]
        _require(len({row["current"].casefold() for row in rows}) == len(rows), "不同工程指向同一设计")
        write_json(work / "design/projects.json", dict(projects=rows))
        report = _child(work, accepted.strip(), game_ok)
        manifest = dict(schema=1, tool=env.tool_version(), created=now(), **report,
                        files={name: sha256(f) for f, name in _paths(root)})
        write_json(root / META, manifest)
        (root / (META + ".sha256")).write_text(sha256(root / META) + "\n", "ascii")
    return _publish(target, build)


def migrate(source, target):
    original = Path(source).expanduser().resolve()
    _require(not Path(target).expanduser().resolve().is_relative_to(original), "迁移目标不能在原封版内")
    m = _verify(original)
    def build(root):
        for name in [*m["files"], META, META + ".sha256"]:
            _copy(_under(original, name), _under(root, name))
    return _publish(target, build)


def cmd(a):
    try:
        if a.action == "create":
            _require(a.to, "请用 --to 指定新封版目录")
            result = create(a.items, a.to, a.accepted, a.game_ok)
        else:
            _require(len(a.items) == 1 and not a.accepted and not a.game_ok, "请只指定一个已封版目录")
            if a.action == "verify":
                _require(not a.to, "校验不需要 --to")
                result = verify(a.items[0])
            else:
                _require(a.to, "请用 --to 指定迁移目标")
                result = migrate(a.items[0], a.to)
    except (ValueError, TypeError, KeyError, struct.error, zipfile.BadZipFile) as exc:
        raise UserError(f"封版数据无效 {exc}") from exc
    emit(result, a.json, f"封版完整性通过。{len(result['projects'])} 个工程，{result['files']} 份文件，"
         f"{len(result['conflicts'])} 对互斥。详见 {result['folder']}。原目录保留。")


def register(add):
    p = add("seal", cmd, "冻结当前外观与来源，按资源互斥拆分合集，校验或搬迁封版副本")
    p.add_argument("action", choices=["create", "verify", "migrate"])
    p.add_argument("items", nargs="+", help="create 接收工程 ID，verify 和 migrate 接收封版根目录")
    p.add_argument("--to", help="新建目标目录，不覆盖已有目录")
    p.add_argument("--accepted", default="", help="本批次均已获外观签收时记录玩家原话")
    p.add_argument("--game-ok", action="append", default=[], help="玩家明确实机确认的工程 ID，可重复")
    return p
