"""The character's look, settled before any action is drawn: four fronts to choose from, then the back of the chosen one.

    dnfmodel style form <ID> [--reference 图 ...]      make, then check, design/<ID>/定妆/清单.json
    dnfmodel style draw <ID> [--number 2 4 | --more]   paint the fronts with the player's Codex, land and check them, one chart
    dnfmodel style draw <ID> --prompts                 only write the prompts: this session paints, then `style land <ID>`
    dnfmodel style pick <ID> 2                         the front the player chose
    dnfmodel style back <ID> [--prompts] [--redo]      its back; from then on every action sheet is drawn from this pair
    dnfmodel style face <职业>                          where the eyes go on this class's head
    dnfmodel style check <1 倍图 ...>                   one sprite against the limits

Form, prompts, landing, limits and charts are the new workflow's own files (h3/引擎), run here as they are and never copied, so
both ways of working keep one standard. engine() gives them the few things they ask their surroundings for. Passing the check
means "built like an official sprite"; which one is best is for the player to say. See references/dnf-style.md.
"""
from __future__ import annotations

import contextlib
import functools
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import types

import dnfmodel_env as env
from . import craft, draw as painter
from .common import UserError, emit, norm, read_json, write_json

KINDS = ("浅", "中", "深")
FORM, LIST, BOARD = "清单.json", "出图清单.json", "外观参考.png"
VIEWS = ("正面", "背面")
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
# The new workflow's names for the steps, and what they are called here.
STEPS = {"定妆画布": "form", "定妆出图": "draw", "定妆落格": "land", "选定妆": "pick", "定妆背面": "back"}
OPTIONS = {"--再抽": "--more", "--重画": "--redo", "--重做": "--redo", "--参考": "--reference", "--只写提示词": "--prompts"}
STYLE = ("Style: Image 1 shows this one character {views}, as finished sprite pixel art enlarged. Draw the character once per cell "
         "with the same richness, tone steps, clean surfaces and outline colours, each outline in the darkest tone of its own material, "
         "readable at small size.")
SIDES = (" Where a pose faces left, the side of the head and body nearest the viewer is the character's own left: show there only what "
         "belongs to the left, while what belongs to the own right side is on the far side, mostly hidden.")


# ---------------------------------------------------------------- the new workflow's modules


def _kit():
    kit = craft.bundled()
    if not kit:
        raise UserError("画风程序不完整。运行 npx -y dnfmodel setup 重新安装。")
    return kit


def _load(name, folder):
    """One of its modules under its own name. Nothing is written into the program's folder, not even a bytecode cache."""
    spec = importlib.util.spec_from_file_location(name, folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name], before = module, sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


@functools.lru_cache(maxsize=1)
def tone():
    """The measures and limits. They need nothing but the picture."""
    return _load("tone", _kit() / "引擎")


@functools.lru_cache(maxsize=1)
def classes():
    """{folder name: its data} of the 16 classes that have a body of their own."""
    return {p.parent.name: read_json(p) for p in sorted((_kit() / "职业库").glob("*/资料.json"))}


class Stop(SystemExit):
    """How its code ends with a sentence for people. It catches this class itself and cuts off the first two characters."""
    pid = ""

    def __init__(self, text):
        super().__init__("✗ " + _here(text, self.pid))


class KMeans:
    """The part of scikit-learn's class its code uses, on scipy: this environment has no scikit-learn."""
    def __init__(self, k, n_init=4, random_state=0):
        self.k, self.runs, self.seed = k, n_init, random_state

    def fit(self, x):
        import warnings
        import numpy as np
        from scipy.cluster.vq import kmeans2
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # an empty cluster is harmless here
            runs = [kmeans2(np.asarray(x, float), self.k, iter=40, minit="++", seed=self.seed + i) for i in range(self.runs)]
        self.cluster_centers_ = min(runs, key=lambda r: ((r[0][r[1]] - x) ** 2).sum())[0]
        return self


class Body:
    """[frame] -> (x, y, RGBA) of the bare body, or of the clothed original when the client cannot be read."""
    def __init__(self, design, data):
        self.design, self.data = design, data

    @functools.lru_cache(maxsize=4)
    def __getitem__(self, slot):
        import numpy as np
        from . import sheet
        frame = sheet.original(self.design, self.data, slot)
        with contextlib.suppress(Exception, SystemExit):
            frame = sheet._mannequins(self.design, [slot], [frame])[0]
        return 0, 0, np.array(frame.convert("RGBA"))


def _game():
    from dnf_paths import GamePathError, require_game
    try:
        return require_game()
    except GamePathError:
        return env.WORK / "没有游戏"   # its code then finds no official outfits and does without


def _job(design, data):
    for name, job in classes().items():
        if job["class"] == data.get("class") and job["equipment"] == data.get("equipment", "equipment"):
            return name, job
    raise UserError(f"画风资料里没有这个职业（{data.get('class')}）。黑暗武士和缔造者分别用男鬼剑、女法师的外观，按那两个职业建工程。")


def folder(design):
    return env.DESIGN / design / "定妆"


def engine(pid):
    """(refsheet3, project row, design): its look module, working on this project's folder."""
    from . import sheet
    row, design, data = sheet._design(pid)
    name, job = _job(design, data)
    sheet.original(design, data, job["待机帧"])   # says what to do when the originals were not prepared
    kit, look = _kit(), folder(design)

    def load(path):
        return dict(职业=name, 落格={}) if Path(path) == look / "角色.json" else read_json(path)
    paths, origin = types.ModuleType("paths"), types.ModuleType("origin")
    vars(paths).update(os=os, sys=sys, json=json, time=time, Path=Path, 人话=type("人话", (Stop,), dict(pid=row["id"])), ROOT=kit, ENG=kit / "引擎", HOME=env.WORK, WORK=env.DESIGN,
                       C={}, val=lambda k, d=None: d, p=Path, jload=load, jsave=lambda path, value, indent=1: write_json(path, value),
                       rel=env.rel, game=_game, use_dnf=lambda: None, role_dir=lambda _: look)
    vars(origin).update(body=lambda _: Body(design, data), frames=lambda _: sheet._reference_dir(design, data))
    if importlib.util.find_spec("av") is None:
        sys.modules["av"] = types.ModuleType("av")   # land.py opens recordings with it, never a still picture
    if importlib.util.find_spec("sklearn") is None:
        cluster = types.ModuleType("sklearn.cluster")
        cluster.KMeans = KMeans
        sys.modules.setdefault("sklearn", types.ModuleType("sklearn"))
        sys.modules["sklearn.cluster"] = cluster
    before = os.environ.get("XGY_ROLE")
    os.environ["XGY_ROLE"] = design
    sys.modules.update(paths=paths, origin=origin)
    try:
        for module in ("ctx", "clean2", "tone", "pitch", "land", "refsheet", "refsheet3"):
            _load(module, kit / "引擎")
    finally:
        os.environ.pop("XGY_ROLE")
        if before is not None:
            os.environ["XGY_ROLE"] = before
        for module in ("paths", "origin"):
            sys.modules.pop(module, None)
    look3 = sys.modules["refsheet3"]
    look3.R.cmd = lambda step, *args: " ".join(["新工艺.cmd", step, *map(str, args)])   # Stop puts it into our words
    return look3, row, design


def _here(text, pid):
    """Its commands as they are written here."""
    text = str(text).replace("新工艺.cmd ", "").replace(f" {pid} ", " ")
    for word, option in OPTIONS.items():
        text = text.replace(word, option)
    for step, name in STEPS.items():
        text = text.replace(step, f"dnfmodel style {name} {pid}")
    return text


def _quiet(call, *args, **kwargs):
    """The lines it printed. Its report is for its own command line; the verdicts are read back from 把关.json."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        try:
            call(*args, **kwargs)
        except Stop as exc:
            raise UserError("\n".join([*_dropped(said.getvalue()), str(exc.code).removeprefix("✗ ")])) from None
    return said.getvalue()


def _dropped(said):
    """The pictures it could not use at all, with the reason: those have no verdict."""
    lines = [line.strip() for line in said.splitlines()]
    return [line for line in lines if re.match(r"\d+ 号(正面|背面)：", line) and not re.search("：(可以给玩家看|建议重画|已有落格图|已定稿)", line)]


# ---------------------------------------------------------------- the steps


def _own_pictures(design):
    home = env.DESIGN / design
    return [p for p in (*sorted(home.glob("front.*")), *sorted((home / "refs").glob("*"))) if p.suffix.lower() in PICTURES][:4]


def form(pid, refs=()):
    look3, row, design = engine(pid)
    look = folder(design)
    path = look / FORM
    made = not path.exists()
    kept = list((look / "参考").glob("参考_*.png"))
    if made or refs or not kept or not (look / "画布_正面.png").exists():
        _quiet(look3.canvas, refs or ([] if kept else _own_pictures(design)))
    if made:
        data = read_json(path)
        data["怎么填"] = _here(data["怎么填"], row["id"]).replace(f"填完运行 dnfmodel style draw {row['id']}", f"填完再运行一次 dnfmodel style form {row['id']}")
        write_json(path, data)
    problem = None
    try:
        _quiet(look3.form)
    except UserError as exc:
        problem = str(exc)
    count = len(list((look / "参考").glob("参考_*.png")))
    if not count:
        problem = (problem + "\n" if problem else "") + f"还没有玩家的参考图：dnfmodel style form {row['id']} --reference 图片路径"
    return dict(path=env.rel(path), created=made, ok=not problem, problem=problem, references=count)


def _paint(look, pid, prompts, after):
    """The list its code just wrote: leave it for this session, or have Codex paint it."""
    path = look / LIST
    data = read_json(path)
    data["说明"] = ("每一条单独画一次：按顺序附上“附图”，把“提示词”文件里的话原样交给画图工具，得到的横图（1536×1024）存成“存成”。"
                  f"不要改图、不要裁。全部存好后运行 {after}")
    write_json(path, data)
    if prompts:
        return dict(list=env.rel(path), pictures=[dict(prompt=env.rel(look / r["提示词"]), images=[env.rel(look / i) for i in r["附图"]],
                                                       out=env.rel(look / r["存成"])) for r in data["要画的"]], next=after)
    rows = painter.run(painter.listed(path))
    if not any(r["ok"] for r in rows):
        raise UserError(painter.report(rows))
    return dict(pictures=rows)


def _whole(look, view):
    """This session may have saved half a file. Its code would stop on that with a system message."""
    for path in sorted(look.glob(f"候选_*_{view}.png")):
        if not painter.is_picture(path):
            raise UserError(f"{env.rel(path)} 打不开，不是完整的图片。重新存一次再运行。")


def _verdicts(look, view):
    data = read_json(look / "把关.json", {})
    rows = [dict(number=int(k.split("_")[0]), ok=not v["硬线"], redraw=v["硬线"], notes=v["提示"], sprite=env.rel(look / f"落格_{k}.png"))
            for k, v in data.items() if k.endswith("_" + view) and (look / f"落格_{k}.png").is_file()]
    return sorted(rows, key=lambda r: r["number"])


def fronts(pid, numbers=(), more=None, prompts=False):
    look3, row, design = engine(pid)
    look, after = folder(design), f"dnfmodel style land {row['id']}"
    if not (look / FORM).exists():
        raise UserError(f"还没有清单。先运行 dnfmodel style form {row['id']}，填好再画。")
    _quiet(look3.draw, which=numbers, more=more, text=True)
    out = _paint(look, row["id"], prompts, after)
    return out if prompts else dict(out, **land(pid, look3=look3))


def land(pid, redo=False, look3=None):
    look3, row, design = (look3, *_names(pid)) if look3 else engine(pid)
    look = folder(design)
    if not (look / "定妆.json").exists():
        raise UserError(f"还没有开始定妆。先运行 dnfmodel style form {row['id']}。")
    _whole(look, "正面")
    dropped = _dropped(_quiet(look3.landall, redo))
    for path in look.glob("标尺_*.png"):   # read from the client for painting only; made again when needed
        path.unlink()
    return dict(charts=[env.rel(p) for p in sorted(look.glob("候选总图*.png"))], candidates=_verdicts(look, "正面"), dropped=dropped,
                next=f"dnfmodel style pick {row['id']} 编号")


def _names(pid):
    from . import sheet
    return sheet._design(pid)[:2]


def pick(pid, number):
    look3, row, design = engine(pid)
    _quiet(look3.R.pick, number)
    both = (folder(design) / "背面.png").exists()
    return dict(number=int(number), back=both, board=reference_board(design), identity=_write_identity(design),
                next=f"dnfmodel sheet plan {row['id']} --next --mannequin" if both else f"dnfmodel style back {row['id']}")


def back(pid, redo=False, prompts=False):
    look3, row, design = engine(pid)
    look, after = folder(design), f"dnfmodel style back {row['id']}"
    number = read_json(look / "定妆.json", {}).get("选定")
    if not number:
        raise UserError(f"先让玩家挑正面：dnfmodel style pick {row['id']} 编号")
    raw, out = look / f"候选_{number}_背面.png", {}
    if not redo:
        _whole(look, "背面")
    try:
        _quiet(look3.back, redo=redo, text=True)
        if not raw.exists():
            out = _paint(look, row["id"], prompts, after)
            if prompts:
                return out
            _quiet(look3.back, text=True)
    except UserError as exc:
        raise UserError(f"{exc}\n重画：{after} --redo" if raw.exists() else str(exc)) from None
    for path in look.glob("标尺_*.png"):
        path.unlink()
    verdict = next(r for r in _verdicts(look, "背面") if r["number"] == int(number))
    return dict(out, number=int(number), chart=env.rel(look / f"正背对照_{number}.png"), verdict=verdict, registered=verdict["ok"],
                board=reference_board(design), next=f"dnfmodel sheet plan {row['id']} --next --mannequin" if verdict["ok"]
                else f"dnfmodel style back {row['id']} --redo（重画）或 dnfmodel style pick {row['id']} {number}（看过觉得能用）")


# ---------------------------------------------------------------- what the action sheets get


def reference_board(design):
    """The chosen front and back side by side, eight pixels a square: Image 1 of every action sheet."""
    import numpy as np
    from PIL import Image
    look = folder(design)
    sprites = [np.array(Image.open(look / f"{v}.png").convert("RGBA")) for v in VIEWS if (look / f"{v}.png").exists()]
    if not sprites:
        return None
    sprites = [a[ys.min():ys.max() + 1, xs.min():xs.max() + 1] for a in sprites for ys, xs in [np.nonzero(a[..., 3])]]
    gap, high = 10, max(a.shape[0] for a in sprites) + 16
    cells = np.full((high, sum(a.shape[1] + gap for a in sprites) + gap, 3), 128, np.uint8)
    x = gap
    for a in sprites:
        part = cells[high - 8 - a.shape[0]:high - 8, x:x + a.shape[1]]
        part[a[..., 3] > 0] = a[a[..., 3] > 0][:, :3]
        x += a.shape[1] + gap
    Image.fromarray(cells.repeat(8, 0).repeat(8, 1)).save(look / BOARD)
    return env.rel(look / BOARD)


def _form(design):
    """({item: what was filled in}, the items that are on one side of the character only)."""
    filled = {k: str(v.get("填") or "").strip().rstrip(".;") for k, v in read_json(folder(design) / FORM, {}).items() if isinstance(v, dict)}
    return filled, [f"on the character's own {side} side only: {filled[key]}" for side, key in (("right", "只在自己右边"), ("left", "只在自己左边"))
                    if filled.get(key) and filled[key].lower() not in ("none", "no", "无", "没有")]


def _write_identity(design):
    """The look in words goes into patch.json, where sheets, repairs and `status` read it, unless somebody wrote it by hand."""
    note, target = folder(design) / "定妆.json", env.DESIGN / design / "patch.json"
    state, data = read_json(note), read_json(target)
    character = data.setdefault("character", {})
    now = str(character.get("identity") or "").strip()
    if now and "TODO" not in now and now != state.get("外观文字"):
        return now
    filled, sides = _form(design)
    character["identity"] = "; ".join(t for t in (filled.get("人物"), filled.get("完整设计"), *sides) if t)
    write_json(target, data)
    write_json(note, dict(state, 外观文字=character["identity"]))
    return character["identity"]


def chosen(design):
    """What `sheet plan` needs of the chosen look, or None while nothing is chosen."""
    look = folder(design)
    if not (look / BOARD).exists() or not (look / "正面.png").exists():
        return None
    both = (look / "背面.png").exists()
    return dict(board=look / BOARD, back=both,
                style=STYLE.format(views="twice, the front view on the left and the back view on the right" if both else "from the front")
                + (SIDES if _form(design)[1] else ""))


# ---------------------------------------------------------------- face and check


def face_of(role):
    """(class id, its data, its face row) for a class id or a name players use."""
    from character_catalog import ROLES
    key = norm(role or "")
    faces = read_json(_kit() / "引擎" / "模板" / "脸模板.json")
    for job in classes().values():
        ident = job["class"] + ("_at" if job["equipment"] == "atequipment" else "")
        if key and key in map(norm, (ident, job["职业"], *ROLES[ident][:1], *ROLES[ident][2].split())):
            return ident, faces[job["前缀"]]
    raise UserError(f"脸模板里没有“{role}”。已有：" + "、".join(j["职业"] for j in classes().values())
                    + "。黑暗武士和男鬼剑、缔造者和女法师共用素体，查那两个。")


def face_text(ident, row):
    eyes = "；".join(f"{name} {q[0]},{q[1]}" for name, q in zip(("上格", "下格") if row["行数"] == 2 else ("一格",), row["瞳"]))
    return "\n".join([
        f"{row['职业']}（{ident}）：头高 {row['头高']} 格，头宽 {row['头宽']} 格，眼睛在光头高度的 {row['眼高比']:.0%}",
        f"近眼：上面压 {row['睫']} 格深睫毛，眼白 {row['白'][0][0]},{row['白'][0][1]}，瞳 {eyes}（24 格头框里的 右,下，从 0 数）"
        + (f"；远眼再往右 {row['瞳距']} 格，没有眼白" if row["远眼"] else "；远眼看不见") + f"；嘴 {row['嘴']} 格",
        "只管眼睛的位置和瞳距。改过眼睛要和改之前并排看神态，变差就不改。"])


def check(path, kind=None, view="front"):
    import numpy as np
    from PIL import Image
    try:
        with Image.open(path) as image:
            a = np.array(image.convert("RGBA"))
    except (OSError, ValueError) as exc:
        raise UserError(f"打不开图片 {path}：{exc}") from None
    a[..., 3] = np.where(a[..., 3] > 127, 255, 0)
    ys, xs = np.nonzero(a[..., 3])
    if a[..., 3].all() or not len(ys) or np.ptp(ys) >= 260:
        raise UserError(f"{Path(path).name} 不是 1 倍大小的透明底小人（高不超过 260 格）。放大的画存成 候选_编号_正面.png，用 dnfmodel style land 查。")
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    found, measured, redraw, notes = tone().gate(a, kind, view == "back")
    return dict(file=str(path), ok=not redraw, kind=found, tall=int(a.shape[0]), redraw=redraw, notes=notes,
                measured={k: round(float(v), 3) for k, v in measured.items()})


# ---------------------------------------------------------------- command


def _verdict_text(r, name):
    return "\n".join([f"{name}：" + ("可以给玩家看" if r["ok"] else "建议重画：" + "；".join(r["redraw"]))] + [f"  提示：{n}" for n in r["notes"]])


def _land_text(r):
    rows = [painter.report(r["pictures"])] if r.get("pictures") else []
    rows += [_verdict_text(c, f"{c['number']} 号") for c in r["candidates"]] + r["dropped"]
    return "\n".join([*rows, "给玩家看：" + "、".join(r["charts"]), "请玩家自己挑一个编号，不要替他选。挑好：" + r["next"]
                      + "。都不满意：把他的话写进清单，再加 --more 抽一组"])


def _list_text(r):
    return f"没有画图。照 {r['list']} 一张一张画好，按名字存好，再运行 {r['next']}：\n" + "\n".join(f"  {p['out']}" for p in r["pictures"])


def cmd_style(a):
    if a.cmd == "face" and not a.target:
        rows = {ident: row for ident, row in (face_of(j["职业"]) for j in classes().values())}
        return emit(rows, a.json, "\n".join(face_text(k, r).splitlines()[0] for k, r in rows.items()))
    if not a.target:
        raise UserError("要写图片路径。" if a.cmd == "check" else f"要写工程：dnfmodel style {a.cmd} <ID>")
    if a.cmd == "check":
        rows = [check(p, a.type, a.view) for p in a.target]
        emit(rows, a.json, "\n".join(_verdict_text(r, f"{Path(r['file']).name}（{r['kind']}色角色，高 {r['tall']} 格）") for r in rows))
        return 0 if all(r["ok"] for r in rows) else 1
    if len(a.target) != (2 if a.cmd == "pick" else 1) or a.cmd == "pick" and not a.target[1].isdigit():
        raise UserError("要写工程和玩家选的编号：dnfmodel style pick <ID> 2" if a.cmd == "pick" else "这个命令一次只收一个目标。")
    pid = a.target[0]
    if a.cmd == "face":
        ident, row = face_of(pid)
        return emit(dict(id=ident, **row), a.json, face_text(ident, row))
    if a.cmd == "form":
        r = form(pid, a.reference or ())
        return emit(r, a.json, f"{r['path']} 填好了，可以画了" if r["ok"] else r["problem"])
    if a.cmd == "draw":
        r = fronts(pid, a.number or (), a.more, a.prompts)
        return emit(r, a.json, _list_text(r) if a.prompts else _land_text(r))
    if a.cmd == "land":
        r = land(pid, a.redo)
        return emit(r, a.json, _land_text(r))
    if a.cmd == "pick":
        r = pick(pid, a.target[1])
        return emit(r, a.json, f"已选定 {r['number']} 号。下一步：{r['next']}")
    r = back(pid, a.redo, a.prompts)
    if a.prompts and "list" in r:
        return emit(r, a.json, _list_text(r))
    text = "\n".join([*([painter.report(r["pictures"])] if r.get("pictures") else []), _verdict_text(r["verdict"], f"{r['number']} 号背面"),
                      f"放大看 {r['chart']}：左右有没有画反，背上有没有长出脸和正面的扣子",
                      ("正背面已登记，动作表会照着画。" if r["registered"] else "没有登记。") + "下一步：" + r["next"]])
    return emit(r, a.json, text)


def register(add):
    sp = add("style", cmd_style, "定妆：填清单，画一组正面给玩家挑，再画选中那张的背面，之后的动作表都照它画")
    sp.add_argument("cmd", choices=["form", "draw", "land", "pick", "back", "face", "check"])
    sp.add_argument("target", nargs="*", help="工程；pick 后面再写编号；face 写职业；check 写 1 倍小人的图")
    sp.add_argument("--reference", nargs="+", help="form：玩家的参考图。不写就用建工程时的那张")
    sp.add_argument("--number", nargs="+", type=int, help="draw：只画这几号")
    sp.add_argument("--more", nargs="?", type=int, const=4, help="draw：再抽几张，编号接着往下排（默认 4 张）")
    sp.add_argument("--prompts", action="store_true", help="draw、back：不调 Codex，只写提示词和出图清单，由当前会话自己画")
    sp.add_argument("--redo", action="store_true", help="land：重新落格；back：把原来的背面挪开重画")
    sp.add_argument("--type", choices=KINDS, help="check：按哪一类检查，不写就按图判断")
    sp.add_argument("--view", choices=["front", "back"], default="front", help="check：正面还是背面")
    return sp
