"""给已完成的帧叠原版武器，查手和武器是否脱开、前后遮挡是否变了。只重算改过的帧。
用法：check_grip.py [帧目录] [--weapon katana|sswd|lswd|club|all] [--out 目录]；或 --前景 查前景层(见 补职业/查前景.py)"""
import argparse, time

from common import *
from front import back_layers, top_layers
import numpy as np
from PIL import ImageDraw, ImageFont
from kit.grip_check import compare, contact_area, detail, image_name, measure

VERSION = "g2"
FONT = font(13)
BG = "#56617a"


def occlusion(i, kind, revised):
    """原版里武器被手、衣服、头发盖住的像素，新版因为整个人在皮肤层而露出来、并且正压在新人物身上的有多少。"""
    row, size = overlay.weapons[kind], (P.canvas, P.canvas)
    cover = np.zeros(size, bool)
    hidden = np.zeros(size, bool)
    for layer in reversed(P.order):   # 从最前往后走，累积盖在武器前面的层
        names = [n for n, after in back_layers(row) if after == layer]
        for n in names:
            hidden |= (np.asarray(overlay.weapon_layer(kind, n, i))[..., 3] >= 128) & cover
        cover |= np.asarray(source.layer_world(layer, i))[..., 3] >= 128
    front = np.logical_or.reduce([np.asarray(overlay.weapon_layer(kind, n, i))[..., 3] >= 128 for n in top_layers(row)])
    return int((hidden & ~front & (np.asarray(revised)[..., 3] >= 128)).sum())


def check(i, kind, revised, folder):
    original = source.native_world(i)
    points = pts(i)
    left, right = overlay.compose(original, i, "native", kind), overlay.compose(revised, i, "new", kind)
    src, dst = measure(original, left, points), measure(revised, right, points)
    notes = compare(src, dst)
    gear = overlay.compose(Image.new("RGBA", original.size), i, "new", kind)
    area = contact_area(original, revised, gear, points) if points else []
    if any(a["review"] for a in area):
        notes.append(f"握点周围人物与武器重叠从 {area[0]['original']} 降到 {area[0]['new']} 像素")
    exposed = occlusion(i, kind, revised)
    rec = dict(notes=notes, exposed=exposed, points=points, special=not points and src["visible"] > 0, pic=None)
    if notes:
        rec["pic"] = image_name(i + 1, kind)
        detail(folder / rec["pic"], (left, right, revised), points, i + 1)
    return rec


def board(name, idx, frames, kind, recs, path):
    """一组动作一张：上原版带武器，中新版带武器，下新版空手；黄圈是原版握点。"""
    rows = [[], [], []]
    for i in idx:
        orig = source.native_world(i)
        rows[0].append(overlay.compose(orig, i, "native", kind))
        rows[1].append(overlay.compose(frames[i], i, "new", kind) if i in frames else None)
        rows[2].append(frames.get(i))
    boxes = [m.getbbox() for r in (rows[0], rows[2]) for m in r if m]
    # 按人物裁，刀尖可以出框，看的是手
    boxes = [source.native_world(i).getbbox() for i in idx] + [frames[i].getbbox() for i in idx if i in frames]
    x0, y0, x1, y1 = min(b[0] for b in boxes) - 14, min(b[1] for b in boxes) - 10, max(b[2] for b in boxes) + 14, max(b[3] for b in boxes) + 8
    z, w, h = 2, (x1 - x0) * 2, (y1 - y0) * 2
    im = Image.new("RGB", (w * len(idx), 20 + 3 * h), BG)
    d = ImageDraw.Draw(im)
    for c, i in enumerate(idx):
        warn = recs.get(i) and recs[i]["notes"]
        d.text((c * w + 3, 1), f"第{i + 1}帧" + (" !" if warn else ""), font=FONT, fill="#ffb0a0" if warn else "white")
        for r in range(3):
            m = rows[r][c]
            if m is None:
                d.text((c * w + 20, 40 + r * h), "还在画", font=FONT, fill="white")
                continue
            t = m.crop((x0, y0, x1, y1)).resize((w, h), Image.Resampling.NEAREST)
            im.paste(t, (c * w, 20 + r * h), t)
            for g in pts(i) if r < 2 else []:
                gx, gy = c * w + (g[0] - x0) * z, 20 + r * h + (g[1] - y0) * z
                d.ellipse((gx - 13, gy - 13, gx + 13, gy + 13), outline="#ffce64")
    im.save(path)


if __name__ == "__main__":
    if "--前景" in sys.argv:      # 全部帧 × 全部武器查前景层: 漏盖和多盖都列出来并出图
        import subprocess
        raise SystemExit(subprocess.run([sys.executable, "-X", "utf8", str(ENG / "补职业/查前景.py"), NAME, "--图", *(x for x in sys.argv[1:] if x != "--前景")]).returncode)
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("frames", nargs="?", default=str(NEW_FRAMES))
    ap.add_argument("--weapon", default=overlay.default)
    ap.add_argument("--out", default=str(OUT0 / "审图/握点"))
    o = ap.parse_args()
    t = time.time()
    kinds = list(overlay.weapons) if o.weapon == "all" else [o.weapon]
    if any(k not in overlay.weapons for k in kinds):
        raise SystemExit("可用武器：" + "、".join(f"{k}({v['label']})" for k, v in overlay.weapons.items()))
    root, summary, reports = safe_out(o.out), {}, {}
    frames, shas = {}, {}
    for i in range(N):
        im, s = read_frame(o.frames, i)
        if im:
            frames[i], shas[i] = im, s
    for kind in kinds:
        folder = safe_out(root / kind)
        state = folder / "report.json"
        old = json.loads(state.read_text("utf-8")) if state.is_file() else {}
        old = old.get("frames", {}) if old.get("version") == VERSION else {}
        recs, redo = {}, set()
        for i in frames:
            r = old.get(str(i))
            if not r or r["sha"] != shas[i]:
                r = dict(check(i, kind, frames[i], folder), sha=shas[i])
                redo.add(i)
            recs[i] = r
        gone = {int(k) for k in old} - set(frames)
        keep = {r["pic"] for r in recs.values() if r["pic"]}
        for p in folder.glob("f*_file*.png"):
            if p.name not in keep:
                p.unlink()
        for n, (name, idx, _) in enumerate(groups()):
            path = folder / f"组{n + 1:02d}_{name}.png"
            if not any(i in frames for i in idx):
                path.unlink(missing_ok=True)
            elif not path.is_file() or any(i in redo or i in gone for i in idx):
                board(name, idx, frames, kind, recs, path)
        write_json(state, dict(version=VERSION, weapon=kind, source=rel(o.frames), frames=recs))
        summary[overlay.weapons[kind]["label"]] = {
            "已查": len(recs), "本次重算": len(redo), "还没画": N - len(recs),
            "要看图判断": {f"第{i + 1}帧(文件{i:04d})": r["notes"] for i, r in recs.items() if r["notes"]},
            "没有握点但看得见武器，要看": [f"第{i + 1}帧" for i, r in recs.items() if r["special"]],
            "武器从衣服后面露到前面超过30像素": {f"第{i + 1}帧": r["exposed"] for i, r in sorted(recs.items(), key=lambda x: -x[1]["exposed"]) if r["exposed"] > 30},
            "图": rel(folder)}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print(f"耗时 {time.time() - t:.1f} 秒。报警只是提示，是否真脱手要打开图看。")
