"""生成给玩家看的对照页：左原版、中旧补丁、右新版。可反复运行，只重画变过的组。
用法：build_page.py [帧目录] [--test 名字]   （--test 时页面写到 pack/out/test/，不动正式页）"""
import argparse, time

from common import *
import front

VERSION = "p1"
TAGS = CFG.get("标注", {})
SIDES = ("native", "old", "new") if OLD_FRAMES else ("native", "new")
LABEL = dict(native="原版", old="旧补丁", new="新版")
FRONT = hashlib.sha1((HERE / "front.py").read_bytes()).hexdigest()[:12]


def with_gear(m, i, side):
    """新版按前景层版的包合成；旧补丁和原版照旧。"""
    if side == "new":
        return front.compose(m, i, overlay.default, front.front_image(i, m))
    return overlay.compose(m, i, "native" if side == "native" else "new", overlay.default)


def crop_box(images):
    boxes = [b for m in images if m is not None and (b := m.getbbox())]
    return (max(0, min(b[0] for b in boxes) - 6), max(0, min(b[1] for b in boxes) - 6),
            min(P.canvas, max(b[2] for b in boxes) + 6), min(P.canvas, max(b[3] for b in boxes) + 6))


def atlas(images, box, path):
    w, h = box[2] - box[0], box[3] - box[1]
    im = Image.new("RGBA", (w * len(images), h))
    for k, m in enumerate(images):
        if m is not None:
            im.paste(m.crop(box), (k * w, 0))
    tmp = path.with_suffix(".tmp")
    im.save(tmp, "PNG")
    tmp.replace(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("frames", nargs="?", default=str(NEW_FRAMES))
    ap.add_argument("--test")
    o = ap.parse_args()
    t = time.time()
    if o.test:
        base = safe_out(OUT / "test" / o.test)
        page, assets, prefix = base / "page.html", safe_out(base / "img"), "img/"
    else:
        page, assets, prefix = safe_out(OUT) / f"打开_{NAME}对照页.html", safe_out(OUT / "预览"), "预览/"
    state = assets / "state.json"
    seen = json.loads(state.read_text("utf-8")) if state.is_file() else {}
    data, new_state, drawn, redone, used = [], {}, 0, 0, set()
    for n, (name, idx, segs) in enumerate(groups()):
        new, old = {i: read_frame(o.frames, i) for i in idx}, {i: read_frame(OLD_FRAMES, i) if OLD_FRAMES else (None, None) for i in idx}
        ready = [int(new[i][0] is not None) for i in idx]
        drawn += sum(ready)
        sig = hashlib.sha1(json.dumps([VERSION, FRONT, overlay.signature, [old[i][1] for i in idx], [new[i][1] for i in idx]]).encode()).hexdigest()[:12]
        files = [f"{n + 1:02d}_{s}_{g}.png" for g in (0, 1) for s in SIDES]
        used.update(files)
        rec = seen.get(name)
        if not rec or rec["sig"] != sig or not all((assets / f).is_file() for f in files):
            bare = {"native": [source.native_world(i) for i in idx], "old": [old[i][0] for i in idx], "new": [new[i][0] for i in idx]}
            boxes = []
            for g in (0, 1):
                view = bare if not g else {s: [m and with_gear(m, i, s) for m, i in zip(bare[s], idx)] for s in SIDES}
                box = crop_box([m for s in SIDES for m in view[s]])
                boxes.append([box[2] - box[0], box[3] - box[1]])
                for s in SIDES:
                    atlas(view[s], box, assets / f"{n + 1:02d}_{s}_{g}.png")
            rec = dict(sig=sig, size=boxes)
            redone += 1
        new_state[name] = rec
        data.append(dict(name=name, no=n + 1, tag=TAGS.get(name, ""), common=name in COMMON, v=rec["sig"], size=rec["size"], ready=ready,
                         frames=[[i, segs[i], HINTS[str(i)].get("delay_ms") or 100] for i in idx]))
    for p in assets.glob("*_*_*.png"):
        if p.name not in used:
            p.unlink()
    write_json(state, new_state)
    data.sort(key=lambda d: (COMMON.index(d["name"]) if d["common"] else 99, d["no"]))
    html = (HERE / "page_template.html").read_text("utf-8")
    for k, v in dict(DATA=json.dumps(data, ensure_ascii=False), PREFIX=json.dumps(prefix), DRAWN=str(drawn), TOTAL=str(N),
                     WEAPON=overlay.weapons[overlay.default]["label"], WHEN=time.strftime("%Y-%m-%d %H:%M"), NAME=NAME, SIDES=json.dumps(SIDES), LABEL=json.dumps([LABEL[s] for s in SIDES], ensure_ascii=False), COLS="，".join(LABEL[s] for s in SIDES),
                     TIMING="播放速度取自职业库里的时长，没有资料的帧按 100 毫秒" if TIMED else "没有这个职业的动作时长资料，全部按每帧 100 毫秒播放").items():
        html = html.replace(f"__{k}__", v)
    tmp = page.with_suffix(".tmp")
    tmp.write_text(html, "utf-8")
    tmp.replace(page)
    full = sum(all(d["ready"]) for d in data)
    print(f"{rel(page)}\n新版已画 {drawn}/{N} 帧，画完 {full}/{len(data)} 组；本次重画 {redone} 组，耗时 {time.time() - t:.1f} 秒")
