"""Player-confirmed visual references. The atomic index points to immutable snapshots within one design."""
from __future__ import annotations

from pathlib import Path
import re
import uuid

from PIL import Image, ImageDraw, ImageFont

from . import plan
from .common import UserError, emit, env, now, patch_data, project, read_json, sha256, write_json


PARTS = dict(face="头脸", hair="发型", outfit="服饰", palette="配色", silhouette="轮廓")


def _selection(text):
    aliases = {v: k for k, v in PARTS.items()}
    if text in ("all", "全部"):
        return list(PARTS)
    keys = [aliases.get(k.strip(), k.strip()) for k in re.split("[,，、]", text or "")]
    if any(k not in PARTS for k in keys):
        raise UserError("--parts 指定要固定的项目（" + "、".join(PARTS.values()) + "），逗号分隔，全部写 all。")
    return [k for k in PARTS if k in keys]


def _region(image, crop):
    if crop is None:
        box = image.getchannel("A").getbbox()
    else:
        try:
            x, y, w, h = map(int, crop.split(","))
        except ValueError:
            raise UserError("--crop 要写成 x,y,宽,高（原画布坐标）。") from None
        if not (0 <= x < x + w <= image.width and 0 <= y < y + h <= image.height):
            raise UserError("--crop 必须在画布内，宽高均为正数。")
        box = (x, y, x + w, y + h)
    if not box or not image.crop(box).getchannel("A").getbbox():
        raise UserError("基准范围里没有可见像素，检查来源帧和 --crop。")
    return list(box)


def _approved_frame(pid, design, frame):
    data = patch_data(design)
    slot = frame - 1
    if not data or slot < 0 or slot >= data.get("frames", 10000):
        raise UserError("--frame 要用本工程的工作台帧号，从 1 开始。")
    with plan.locked(plan.path_of(design)):
        groups = plan.clips(design)
        approvals = [(name, record) for name, record in plan.approvals(design, data).items()
                     if slot in groups.get(name, ())]
        # An individually selected pilot can have just a list of frame numbers, without named actions.
        saved = plan.load(design)
        pilot = saved.get("pilot") or {}
        if slot in pilot.get("slots", []) and not pilot.get("actions") and not approvals:
            approvals.append(("小样", saved.get("pilot_approved") or {}))
        fingerprint = plan.frame_sha(design, data, slot)
        for name, record in approvals:
            if record.get("source") != "user" or not fingerprint or (record.get("frames") or {}).get(str(slot)) != fingerprint:
                continue
            image = plan.frame_image(design, data, slot)
            if image is not None and plan.frame_sha(design, data, slot) == fingerprint:
                return image, dict(project=pid, design=design, frame=frame, slot=slot, action=name, frame_sha=fingerprint,
                                   approval={k: record.get(k) for k in ("t", "source", "note")})
    raise UserError(f"第 {frame} 帧缺少和当前画面一致的玩家确认记录。请核对玩家已确认的小样或动作，不能代签。")


def _folder(root, design):
    if not isinstance(design, str) or not design or design in (".", "..") or re.search(r"[\\/:]", design):
        raise UserError("无效的基准工程目录。")
    folder = Path(root) / "design" / design / "baseline"
    if folder.resolve() != Path(root).resolve() / "design" / design / "baseline":
        raise UserError("基准目录不能指向其他位置。")
    return folder


def _design(pid):
    row = project(pid)
    return row.get("current") or (row.get("designs") or [pid])[0]


def _version(folder, key):
    return folder / "versions" / key


def _read(folder, history=False):
    """Verify the active set before returning paths, including paths served by the workbench."""
    path = folder / "index.json"
    if not path.exists() and not (folder / "versions").exists():
        return {}, {}
    try:
        index = read_json(path)
        versions = index["versions"]
        if (index["schema"] != 1 or not isinstance(versions, dict) or not versions
                or next(reversed(versions)) != index["current"]):
            raise ValueError("无效的索引")
        records = {}

        def check(key, name, digest):
            p = _version(folder, key) / name
            if p.resolve() != folder.resolve() / "versions" / key / name:
                raise ValueError("版本文件指向其他位置")
            if sha256(p) != digest:
                raise ValueError(f"{key}/{name} 摘要不符")
            return p

        def load(key):
            if key in records:
                return records[key]
            if not re.fullmatch(r"v[0-9a-f]{16}", key):
                raise ValueError("无效的版本号")
            record = read_json(check(key, "manifest.json", versions[key]))
            if (record["schema"] != 1 or record["id"] != key or not record["confirmed_by"].strip()
                    or record["source"]["approval"]["source"] != "user"):
                raise ValueError("缺少版本或玩家确认记录")
            check(key, "frame.png", record["frame_sha256"])
            check(key, "board.png", record["board_sha256"])
            records[key] = record
            return record

        current = load(index["current"])
        for key in versions if history else [current["id"]]:
            parts = load(key)["parts"]
            if not parts or any(k not in PARTS or k not in load(ref)["selection"] for k, ref in parts.items()):
                raise ValueError("基准项目不完整")
        return index, records
    except (KeyError, TypeError, AttributeError, ValueError, RuntimeError, OSError, UserError) as exc:
        raise UserError(f"视觉基准损坏（{folder.name}，{exc}），请从快照恢复基准目录再出图。") from exc


def approved_reference(root, pid):
    """Workbench uses the design ID and its own workspace root, independent of the CLI registry."""
    folder = _folder(root, pid)
    index, _ = _read(folder)
    return _version(folder, index["current"]) / "board.png" if index else None


def _groups(parts):
    for key in dict.fromkeys(parts[k] for k in PARTS if k in parts):
        yield key, [k for k in PARTS if parts.get(k) == key]


def _board(folder, parts, records):
    groups = list(_groups(parts))
    board = Image.new("RGB", (320 * len(groups), 400), "#232831")
    draw = ImageDraw.Draw(board)
    try:
        font = ImageFont.truetype("msyh.ttc", 17)
        labels = PARTS
    except OSError:
        font = ImageFont.load_default()
        labels = {k: k for k in PARTS}
    for i, (key, keys) in enumerate(groups):
        record = records[key]
        x = i * 320
        draw.text((x + 12, 9), " / ".join(labels[k] for k in keys), font=font, fill="#eff4fa")
        draw.rectangle((x + 10, 44, x + 309, 343), fill="#626b7a")
        with Image.open(_version(folder, key) / "frame.png") as original:
            tile = original.crop(record["box"])
        scale = 292 / max(tile.size)
        if scale > 1:
            scale = int(scale)
        zoom = tile.resize(tuple(max(1, round(v * scale)) for v in tile.size), Image.Resampling.NEAREST)
        board.paste(zoom, (x + 160 - zoom.width // 2, 194 - zoom.height // 2), zoom)
        draw.text((x + 12, 358), f"#{record['source']['frame']}", font=font, fill="#b1c4da")
        if "palette" in keys:
            colors = sorted(((n, c) for n, c in tile.getcolors(tile.width * tile.height) if c[3] >= 128), reverse=True)
            for j, (_, rgba) in enumerate(colors[:8]):
                left = x + 78 + j * 29
                draw.rectangle((left, 357, left + 26, 381), fill=rgba[:3])
    return board


def set_baseline(pid, frame, parts, note, confirmed_by, crop=None):
    if not (confirmed_by or "").strip() or not (note or "").strip() or not frame:
        raise UserError("需要 --frame、--note 外观说明和 --confirmed-by 玩家确认该基准的原话或工作台记录。")
    selection = _selection(parts)
    design = _design(pid)
    folder = _folder(env.WORK, design)
    with plan.locked(folder / "index.json"):
        index, records = _read(folder)
        image, source = _approved_frame(pid, design, frame)
        box = _region(image, crop)
        key = "v" + uuid.uuid4().hex[:16]
        active = dict(records[index["current"]]["parts"]) if index else {}
        active.update(dict.fromkeys(selection, key))
        record = dict(schema=1, id=key, created=now(), parts=active, selection=selection, box=box, source=source,
                      note=note.strip(), confirmed_by=confirmed_by.strip())
        records[key] = record
        base = _version(folder, key)
        base.mkdir(parents=True)
        image.save(base / "frame.png")
        _board(folder, active, records).save(base / "board.png")
        record.update(frame_sha256=sha256(base / "frame.png"), board_sha256=sha256(base / "board.png"))
        write_json(base / "manifest.json", record)
        versions = dict(index.get("versions", {}))
        versions[key] = sha256(base / "manifest.json")
        write_json(folder / "index.json", dict(schema=1, current=key, versions=versions))
        return context(pid)


def context(pid, history=False):
    design = _design(pid)
    folder = _folder(env.WORK, design)
    index, records = _read(folder, history)
    current = index.get("current")
    active = records[current]["parts"] if current else {}
    board = env.rel(_version(folder, current) / "board.png") if current else None
    refs = [board] if board else []
    parts, lines = {}, []
    for key, keys in _groups(active):
        item = records[key]
        frame = env.rel(_version(folder, key) / "frame.png")
        refs.append(frame)
        fields = ("source", "frame_sha256", "box", "note", "confirmed_by", "created")
        ref = dict(version=key, image=frame, **{k: item[k] for k in fields})
        parts.update(dict.fromkeys(keys, ref))
        lines.append("、".join(PARTS[k] for k in keys) + "：" + item["note"])
    prompt = f"按玩家确认的视觉基准 {board} 保持以下特征，只参考外观，姿势仍按目标帧。\n" + "\n".join(lines) if board else ""
    result = dict(active=bool(board), project=pid, design=design, version=current, board=board, references=refs,
                  board_sha256=records[current]["board_sha256"] if current else None, prompt=prompt,
                  parts=parts, missing=[k for k in PARTS if k not in active])
    if history:
        result["history"] = [dict(records[k], board=env.rel(_version(folder, k) / "board.png")) for k in index.get("versions", {})]
    return result


def cmd_baseline(a):
    if a.action == "set":
        result = set_baseline(a.project, a.frame, a.parts, a.note, a.confirmed_by, a.crop)
    else:
        result = context(a.project, a.history)
    lines = [result["prompt"] or "尚未固定视觉基准。"]
    if result["missing"]:
        lines.append("未固定：" + "、".join(PARTS[k] for k in result["missing"]))
    for entry in result.get("history", []):
        lines.append(f"{entry['created']}  {entry['note']}  {entry['board']}")
    emit(result, a.json, "\n".join(lines))


def register(add):
    sp = add("baseline", cmd_baseline, "固定玩家确认的角色外观，供动作表和返修使用")
    sp.add_argument("action", choices=["set", "show"], help="set 从已确认的帧更新指定项目，show 查看并校验基准")
    sp.add_argument("project", help="工程 ID")
    sp.add_argument("--frame", type=int, help="工作台帧号，从 1 开始")
    sp.add_argument("--parts", help="逗号分隔：头脸、发型、服饰、配色、轮廓，或 face,hair,outfit,palette,silhouette。全部写 all")
    sp.add_argument("--crop", help="拼图取景 x,y,宽,高，默认显示完整人物，始终保留整张透明原图")
    sp.add_argument("--note", help="要保持的外观细节")
    sp.add_argument("--confirmed-by", help="玩家明确确认这些项目的原话或工作台记录，不能代签")
    sp.add_argument("--history", action="store_true", help="show 同时检查并列出历次更新")
    return sp
