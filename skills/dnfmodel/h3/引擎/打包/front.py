"""前景层：把新人物里"原版会挡住武器"的那几块像素，再放一份到上衣 a 层（画在武器中层之后、武器前层之前）。
遮罩每次都按当前画稿和原版图层现算，不写死像素；人物重画后重跑即可。
哪些帧要前景层写在 角色.json 的“前景层”。--scan 列出名单外武器露出较多的帧，看图后再决定要不要加。这个文件只看效果，不打包。
--gate 打包前自动跑：全部帧 × 全部武器，还有武器该挡没挡（漏登记）就列出来并返回 1。确认无误的在“前景层”里登记“豁免”。"""
import argparse

from common import *
import numpy as np
from PIL import ImageDraw, ImageFont

FC = CFG.get("前景层", {})
_w = FC.get("帧", "握着的")
_held = [i for i in range(N) if HINTS[str(i)].get("grip")]
FRAMES = [i for i in (range(N) if _w == "全部" else _held if _w == "握着的" else _w) if i not in FC.get("除外", [])]
NEAR_ONLY = FC.get("规则") == "握点附近照原版"      # 双面夹层武器(如太刀): 握点附近不延伸; 否则凡原版没压在身上的后层武器都放到身后
LEAST = FC.get("最少像素", 4)
SINGLE = {int(k): v for k, v in FC.get("单帧", {}).items()}      # {帧号: {"延伸": 0, "清碎": 14}}; 没写的帧照通用规则
LIMIT = FC.get("漏登记上限", 29)                                  # 超过这么多格才算漏登记
SPECK = 24                  # 不大于这么多像素的孤立武器碎块
HANDLE = 28                 # 握点周围这么远算刀柄
GROW, MARGIN = 8, 3         # 沿武器往外延伸的上限；给其他外形的武器留的边


def idle():
    """“单帧”里写了却不起作用的 -> 提示语"""
    out = [i for i in SINGLE if i not in FRAMES]
    grow = [i for i, v in SINGLE.items() if "延伸" in v and i not in out and not (NEAR_ONLY and HINTS[str(i)].get("grip"))]
    say = [f"前景层“单帧”里的 {'、'.join(map(str, out))} 帧不在“帧”的名单里，写了不起作用。先把帧号加进“帧”"] if out else []
    if grow:
        say.append(f"前景层“单帧”里 {'、'.join(map(str, grow))} 帧的“延伸”不起作用：" + ("这几帧没有登记握点，武器本来就整段放到身后" if NEAR_ONLY else "只有“规则”写“握点附近照原版”时才用它"))
    return say


def solid(im):
    return np.asarray(im)[..., 3] >= 128


def tail(n):
    return n.rstrip("0123456789")[-1]


def back_layers(row):
    """[(会被人物挡住的武器层, 插在哪一层人物后面)]。多层武器(弓)在 资料.json 的“后方各层”里逐层写明, 其余照旧。"""
    if row.get("后方各层"):
        return list(row["后方各层"].items())
    return [(n, after) for n, after in ((row["layers"][0], overlay.after_layer), (row.get("middle_layer"), overlay.middle_after)) if n]


def top_layers(row):
    """画在人物最前面、前景层也挡不住的武器层。"""
    if not overlay.overlay_only:
        return [row["layers"][1]]
    back = {n for n, _ in back_layers(row)}
    return [n for n in row["layers"] if n not in back and tail(n) != "g"]


def spread(m):
    p = np.pad(m, 1)
    return p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]


@lru_cache(maxsize=64)
def native_relation(i):
    """{武器: (被身体挡住, 压在身体上面, 露在空背景上)}，以及原版盖在武器中层前面的身体区域。"""
    body = solid(source.native_world(i))
    out, over = {}, np.zeros(body.shape, bool)
    for kind, row in overlay.weapons.items():
        cover, hidden, seen = (np.zeros(body.shape, bool) for _ in range(3))
        for layer in reversed(P.order):
            for n, after in back_layers(row):
                if after == layer:
                    if n == row.get("middle_layer") or (not NEAR_ONLY and not row.get("middle_layer")):      # 没有中层武器时用后层算
                        over |= cover
                    w = solid(overlay.weapon_layer(kind, n, i))
                    hidden |= w & cover
                    seen |= w & ~cover
            cover |= solid(source.layer_world(layer, i))
        hidden &= ~seen
        out[kind] = hidden, seen & body, seen & ~body
    return out, over


def mask(i, im):
    body, (rel, over) = solid(im), native_relation(i)
    hidden, onbody, outside = (np.logical_or.reduce([r[k] for r in rel.values()]) for k in range(3))
    m = hidden & body & ~onbody
    if not NEAR_ONLY:                        # 后层武器在原版里只压在光身子上, 头发衣服都盖着它; 新人物更宽, 凡原版没压在身上的后层像素一律放到身后
        m |= outside & body & ~onbody
    else:
        path = outside & body & ~onbody & ~near_grip(i)          # 新人物比原版大出来的地方：挡住的那段继续挡到新轮廓为止
        if HINTS[str(i)].get("grip"):
            for _ in range(SINGLE.get(i, {}).get("延伸", GROW)):
                m |= spread(m) & path
        else:                                # 没登记握点又进名单的是背在身后的武器，整段都放到身后
            m |= path
    near = m
    for _ in range(MARGIN):
        near = spread(near)
    m |= near & over & body & ~onbody & ~outside
    m |= specks(i, body, m)
    few = SINGLE.get(i, {}).get("清碎", 0)       # 这一帧里连握点附近的小碎块也盖掉
    return m | specks(i, body, m, few, False) if few else m


def near_grip(i):
    """握点周围是手和刀柄，前后关系只照原版，不往外延伸，也不清碎块。"""
    y, x = np.ogrid[:P.canvas, :P.canvas]
    return np.logical_or.reduce([np.hypot(x - g[0], y - g[1]) <= HANDLE for g in pts(i)] or [np.zeros((P.canvas, P.canvas), bool)])


def specks(i, body, m, limit=SPECK, spare_hand=True):
    """原版发丝缝里漏出的武器碎点，挡住大段后会变成孤零零的小块；离握点远的才清，任何武器的大块都不动。"""
    small, keep = np.zeros(m.shape, bool), np.zeros(m.shape, bool)
    hand = near_grip(i) if spare_hand else keep.copy()
    for kind, row in overlay.weapons.items():
        w = np.logical_or.reduce([solid(overlay.weapon_layer(kind, n, i)) for n in (*row["layers"], row.get("middle_layer")) if n])
        left = w & ~m
        while left.any():
            c = np.zeros(m.shape, bool)
            c[tuple(np.argwhere(left)[0])] = True
            size = 0
            while (n := int(c.sum())) != size:
                size, c = n, spread(spread(c)) & left     # 相隔 1 像素也算连着
            left &= ~c
            alone = size <= limit and not (c & ~body).any() and not (c & hand).any()
            small |= c if alone else False
            keep |= c if not alone else False
    return small & ~keep & body


def front_image(i, im):
    """前景层图；没有内容时返回 None。像素原样取自人物，只取完全不透明的，叠两遍不会变色。"""
    if i not in FRAMES:
        return None
    a = np.asarray(im)
    m = mask(i, im) & (a[..., 3] == 255)
    if m.sum() < max(2, LEAST):          # 只剩 1 格的图层回读不出来
        return None
    return Image.fromarray(np.where(m[..., None], a, 0).astype("uint8"), "RGBA")


def compose(im, i, kind, front):
    row = overlay.weapons[kind]
    if overlay.overlay_only:             # 和 character_preview 的通用叠法同一顺序: g 在人物后面, d/b 压在人物上, 其余在最前
        out, L = Image.new("RGBA", im.size), row["layers"]
        top = top_layers(row)
        parts = [n for n in L if tail(n) == "g"] + [im] + [n for n in L if tail(n) in "db"]
        parts += [n for n in L if tail(n) not in "gdb" and n not in top] + [front] + top
    else:
        out, parts = im.copy(), (row["layers"][0], row.get("middle_layer"), front, row["layers"][1])
    for part in parts:
        if part is not None:
            out.alpha_composite(part if isinstance(part, Image.Image) else overlay.weapon_layer(kind, part, i))
    return out


def stats(i, im, front):
    """{武器: [还没挡住, 误挡(原版压在身体上面的), 应挡, 刀柄被多盖掉的(握点附近原版看得见的)]}"""
    body, f = solid(im), solid(front) if front else np.zeros((P.canvas, P.canvas), bool)
    res = {}
    for k, (hidden, onbody, outside) in native_relation(i)[0].items():
        top = np.logical_or.reduce([solid(overlay.weapon_layer(k, n, i)) for n in top_layers(overlay.weapons[k])])
        res[k] = [int((hidden & body & ~f & ~top).sum()), int((onbody & f & ~top).sum()), int((hidden & body & ~top).sum()),
                  int(((onbody | outside) & near_grip(i) & f & ~top).sum())]
    return res


def excused(i, kind):
    """角色.json 前景层.豁免 = {帧号: "全部" 或 [武器代号或中文名]}，看过图确认没问题的才写。"""
    e = FC.get("豁免", {}).get(str(i), [])
    return e == "全部" or kind in e or overlay.weapons[kind]["label"] in e


def missing(folder, limit=None):
    """[(帧, 武器代号, 格数)]：加了现在的前景层以后，原版被身体挡住、新人物却还露在身前的武器超过上限的地方。豁免的不算。"""
    out, limit = [], LIMIT if limit is None else limit
    for i in range(N):
        im = read_frame(folder, i)[0]
        if im:
            out += [(i, k, v[0]) for k, v in stats(i, im, front_image(i, im)).items() if v[0] > limit and not excused(i, k)]
    return out


def triple(i, im, kind, z=3, pad=26):
    a, f = source.native_world(i), front_image(i, im)
    base = overlay.compose(im, i, "new", kind)
    assert np.array_equal(np.asarray(compose(im, i, kind, None)), np.asarray(base)), i
    ims = [overlay.compose(a, i, "native", kind), base, compose(im, i, kind, f)]
    q = [a.getbbox(), im.getbbox()]
    box = min(b[0] for b in q) - pad, min(b[1] for b in q) - 8, max(b[2] for b in q) + pad, max(b[3] for b in q) + 6
    w, h = (box[2] - box[0]) * z, (box[3] - box[1]) * z
    out = Image.new("RGB", (3 * w + 8, h + 20), "#56617a")
    d, font = ImageDraw.Draw(out), globals()["font"](13)
    for c, (m, t) in enumerate(zip(ims, ("原版", "基础版", "前景层版"))):
        x = c * (w + 4)
        d.text((x + 3, 1), f"{i:04d} {overlay.weapons[kind]['label']} {t}", font=font, fill="white")
        m = m.crop(box).resize((w, h), 0)
        out.paste(m, (x, 20), m)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("frames_dir", nargs="?", default=str(NEW_FRAMES))
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--frames")
    ap.add_argument("--sheet", default=str(OUT0 / "审图/前景层"))
    o = ap.parse_args()
    for t in idle():
        print("  注意：" + t)
    if o.gate:
        bad = {}
        for i, k, n in missing(o.frames_dir):
            bad.setdefault(i, []).append(f"{overlay.weapons[k]['label']} {n} 格")
        if not bad:
            print(f"前景扫描通过：{N} 帧 × {len(overlay.weapons)} 种武器，没有漏登记。")
            raise SystemExit(0)
        print(f"有 {len(bad)} 帧的武器本该被身体挡住，却露在身前，先不打包：")
        for i, v in bad.items():
            print(f"  {i:04d}  " + "、".join(v))
        import subprocess
        r = subprocess.run([sys.executable, "-X", "utf8", str(ENG / "补职业/查前景.py"), NAME, "--图", "--帧", ",".join(map(str, bad))], capture_output=True, text=True, encoding="utf-8")
        pics = [x for x in r.stdout.splitlines() if x.endswith(".png")]
        print("对照图（左原版，中现在，右加了前景层）：" + ("、".join(pics) or "没画出来 " + r.stderr[-200:]))
        print(f"要改：把帧号加进 角色.json 的“前景层”的“帧”\n看过没问题：在“前景层”里写 “豁免”，例如 "
              + json.dumps({"豁免": {str(next(iter(bad))): "全部"}}, ensure_ascii=False)[1:-1] + "（也可以只写武器名的列表）")
        raise SystemExit(1)
    if o.scan:
        for i in range(N):
            im = read_frame(o.frames_dir, i)[0]
            if im and i not in FRAMES:
                n = {overlay.weapons[k]["label"]: v[0] for k, v in stats(i, im, None).items()}
                if max(n.values()) > 30:
                    print(f"{i:04d}", n)
        raise SystemExit
    out = safe_out(o.sheet)
    for i in ([int(x) for x in o.frames.split(",")] if o.frames else FRAMES):
        im = read_frame(o.frames_dir, i)[0]
        if im is None:
            print(f"{i:04d} 还没画")
            continue
        f = front_image(i, im)
        s = stats(i, im, f)
        print(f"{i:04d} 前景 {int(solid(f).sum()) if f else 0} 像素；没挡住/误挡/应挡/刀柄多盖：", {overlay.weapons[k]["label"]: v for k, v in s.items()})
        t = [triple(i, im, k) for k in overlay.weapons]
        sheet = Image.new("RGB", (2 * t[0].width + 10, 2 * t[0].height + 10), "#1b1f2a")
        for n, m in enumerate(t):
            sheet.paste(m, (n % 2 * (m.width + 10), n // 2 * (m.height + 10)))
        sheet.save(out / f"{i:04d}_三联.png")
