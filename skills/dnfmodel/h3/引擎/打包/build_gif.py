"""全动作对比 GIF：左原版、右新版，叠默认武器，两边同坐标同裁剪，整数倍最近邻。缺帧就停。
用法：build_gif.py [帧目录] [--test] [--front] [--scale 倍数]   （--front 按前景层版合成，文件名带“_前景层版”；--test 跳过缺帧，文件名带“试跑”）"""
import argparse, time
from collections import Counter

from common import *
import numpy as np
from PIL import ImageDraw, ImageFont, ImageSequence

BG, BAR, INK, SOFT = (86, 97, 122), (27, 31, 42), (255, 255, 255), (201, 167, 255)
TOP, GAP = 64, 4            # 顶栏高、两边中缝（输出像素）
FONT = lambda s: globals()["font"](s)


def flat(im):
    w = Image.new("RGBA", im.size, BG + (255,))
    w.alpha_composite(im)
    return np.asarray(w)[..., :3]


def key(rgb):
    a = rgb.astype(np.uint32)
    return a[..., 0] << 16 | a[..., 1] << 8 | a[..., 2]


def unkey(k):
    k = np.asarray(k, np.uint32)
    return np.stack([k >> 16, k >> 8 & 255, k & 255], -1).astype(np.uint8)


def make_palette(body, rest):
    """新版人物的颜色原样占位；其余名额给原版和武器。共 255 色，留 1 格给 GIF 压缩。"""
    fixed = list(dict.fromkeys([int(key(np.array(c))) for c in (BG, BAR, INK, SOFT)] + [k for k, _ in body.most_common()]))
    exact = len(fixed) <= 160
    if not exact:
        fixed = fixed[:4]
        rest = rest + body
    left = Counter({k: n for k, n in rest.items() if k not in set(fixed)})
    room = 255 - len(fixed)
    if len(left) <= room:
        extra = list(left)
    else:   # 每种颜色按出现次数开方计权，免得大面积黑衣服吃光名额
        ks = np.fromiter(left, np.uint32)
        reps = np.maximum(1, np.sqrt(np.fromiter(left.values(), float)).astype(int))
        px = unkey(np.repeat(ks, np.minimum(reps, 200)))
        q = Image.fromarray(px[None]).quantize(room, method=Image.Quantize.MEDIANCUT, kmeans=3, dither=0)
        extra = [int(k) for k in key(np.array(q.getpalette()[:room * 3], np.uint8).reshape(-1, 3))]
    return unkey(list(dict.fromkeys(fixed + extra))), exact


def lookup(keys, pal):
    ks = np.array(sorted(keys), np.uint32)
    p, out, err = pal.astype(np.int32), np.zeros(len(ks), np.uint8), np.zeros(len(ks))
    for s in range(0, len(ks), 2000):
        d = ((unkey(ks[s:s + 2000]).astype(np.int32)[:, None] - p[None]) ** 2).sum(-1)
        out[s:s + 2000], err[s:s + 2000] = d.argmin(1), np.sqrt(d.min(1))
    return ks, out, err


def front_view(im, i):
    import front
    return front.compose(im, i, overlay.default, front.front_image(i, im))


def write(path, names, by, frames, scale, front=False):
    plan = []       # (组名, 本组第几, 本组总数, 文件序号, 毫秒)
    for name in names:
        idx = [i for i in by[name] if i in frames]
        ms = [HINTS[str(i)].get("delay_ms") or 100 for i in idx]
        plan += [(name, by[name].index(i) + 1, len(by[name]), i, d) for i, d in zip(idx, ms)] * (2 if 1 < len(idx) <= 5 or len(idx) > 1 and sum(ms) < 700 else 1)
    used = sorted({p[3] for p in plan})
    pairs, boxes, body, rest = {}, [], Counter(), Counter()
    for i in used:
        a = overlay.compose(source.native_world(i), i, "native", overlay.default)
        b = front_view(frames[i], i) if front else overlay.compose(frames[i], i, "new", overlay.default)
        boxes += [a.getbbox(), b.getbbox()]
        k, n = np.unique(key(flat(frames[i])), return_counts=True)
        body.update(dict(zip(k.tolist(), n.tolist())))
        pairs[i] = (key(flat(a)), key(flat(b)))
        for s in pairs[i]:
            k, n = np.unique(s, return_counts=True)
            rest.update(dict(zip(k.tolist(), n.tolist())))
    pad = 4
    box = (min(b[0] for b in boxes) - pad, min(b[1] for b in boxes) - pad, max(b[2] for b in boxes) + pad, max(b[3] for b in boxes) + pad)
    box = (max(0, box[0]), max(0, box[1]), min(P.canvas, box[2]), min(P.canvas, box[3]))
    pal, exact = make_palette(body, rest)
    ks, idx_of, err = lookup(rest.keys() | body.keys(), pal)
    cut = np.s_[box[1]:box[3], box[0]:box[2]]
    small = {i: tuple(idx_of[np.searchsorted(ks, s[cut])] for s in p) for i, p in pairs.items()}
    del pairs
    h, w = small[used[0]][0].shape
    W, H = 2 * w * scale + GAP, h * scale + TOP
    white, soft = 2, 3
    flat_pal = pal.reshape(-1).tolist() + [0] * (768 - pal.size)
    big, mid = FONT(24), FONT(20)

    def page(p):
        name, k, n, i, _ = p
        a = np.full((H, W), 1, np.uint8)
        for s, x in zip(small[i], (0, w * scale + GAP)):
            a[TOP:, x:x + w * scale] = np.repeat(np.repeat(s, scale, 0), scale, 1)
        im = Image.fromarray(a)
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((W // 2, 4), f"{name}　第 {i + 1} 帧（本组 {k}/{n}）", font=big, fill=white, anchor="ma")
        d.text((w * scale // 2, 36), "原版", font=mid, fill=white, anchor="ma")
        d.text((w * scale + GAP + w * scale // 2, 36), "新版", font=mid, fill=soft, anchor="ma")
        im = Image.frombytes("P", im.size, im.tobytes())
        im.putpalette(flat_pal)
        return im

    delays, carry = [], 0      # GIF 只能到 10 毫秒，零头滚到下一帧，总时长不变
    for p in plan:
        cs = int((p[4] + carry) / 10 + .5)
        carry += p[4] - cs * 10
        delays.append(cs * 10)
    tmp = path.with_suffix(".tmp")
    page(plan[0]).save(tmp, "GIF", save_all=True, append_images=(page(p) for p in plan[1:]), duration=delays, loop=0, disposal=1, optimize=False)
    # 回读：帧数、每帧时长、每帧像素
    bad, got = [], []
    with Image.open(tmp) as g:
        count = g.n_frames
        for k, f in enumerate(ImageSequence.Iterator(g)):
            got.append(f.info.get("duration"))
            if k < len(plan) and not np.array_equal(np.asarray(f.convert("RGB")), pal[np.asarray(page(plan[k]))]):
                bad.append(k)
    e = dict(zip(ks.tolist(), err.tolist()))
    mean = lambda c: round(sum(e[k] * n for k, n in c.items() if k != int(key(np.array(BG)))) / max(1, sum(n for k, n in c.items() if k != int(key(np.array(BG))))), 2)
    ok = count == len(plan) and got == delays and not bad
    if ok:
        tmp.replace(path)
    first, last = plan[0], plan[-1]
    return dict(通过=ok, 文件=rel(path if ok else tmp), 大小MB=round((path if ok else tmp).stat().st_size / 2**20, 2), 尺寸=[W, H], 倍数=scale, 裁剪范围=list(box),
                组数=len(names), 计划帧数=len(plan), 读回帧数=count, 时长不符=sum(x != y for x, y in zip(got, delays)), 像素不符的帧=bad,
                总时长秒=round(sum(delays) / 1000, 2), 登记总时长秒=sum(p[4] for p in plan) / 1000,
                首帧=f"{first[0]} 第{first[3] + 1}帧", 末帧=f"{last[0]} 第{last[3] + 1}帧",
                颜色=dict(新版人物颜色数=len(body) - 1, 新版人物原色保留=exact, 新版平均色差=mean(body), 新版最大色差=round(max(e[k] for k in body), 1), 原版和武器平均色差=mean(rest), 原版和武器最大色差=round(max(e[k] for k in rest), 1)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("frames", nargs="?", default=str(NEW_FRAMES))
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--front", action="store_true")
    ap.add_argument("--scale", type=int, default=2)
    o = ap.parse_args()
    t = time.time()
    frames, shas = {}, {}
    for i in range(N):
        im, s = read_frame(o.frames, i)
        if im:
            frames[i], shas[f"{i:04d}"] = im, s
    missing = [i for i in range(N) if i not in frames]
    if missing and not o.test:
        raise SystemExit(f"还差 {len(missing)} 帧，未出 GIF。缺的文件号：{missing}")
    by = {g[0]: g[1] for g in groups()}
    order = [n for n in COMMON if n in by] + [n for n in by if n not in COMMON]
    tag, out = ("_前景层版" if o.front else "") + ("_试跑" if o.test else ""), safe_out(OUT)
    result = {}
    for title, names in ((f"{NAME}_全动作对比", order), (f"{NAME}_常用动作对比", [n for n in SHORT if n in by] or order[:8])):
        result[title] = write(out / f"{title}{tag}.gif", [n for n in names if any(i in frames for i in by[n])], by, frames, o.scale, o.front)
    report = dict(结果=result, 跳过的缺帧文件号=missing, 整组没有帧=[n for n in order if not any(i in frames for i in by[n])], 输入=rel(o.frames), 前景层版=o.front, 帧指纹=shas, 说明=("时长来自职业库，没有的按 100 毫秒" if TIMED else "没有这个职业的动作时长资料，全部按 100 毫秒预览") + "，不是游戏实际速度", 耗时秒=round(time.time() - t, 1))
    write_json(out / f"{NAME}_GIF校验{tag}.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "帧指纹"}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if all(r["通过"] for r in result.values()) else 1)
