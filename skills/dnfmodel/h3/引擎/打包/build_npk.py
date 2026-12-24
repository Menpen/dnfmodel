"""把一个帧目录打成离线 NPK，再从磁盘回读逐像素比对。不安装。
用法：build_npk.py [帧目录] [--front] [--out 目录] [--name 文件名.NPK]
--front：另出前景层版，把该挡住武器的像素再放一份到上衣 a 层（遮罩见 front.py），不动基础版。"""
import argparse, hashlib, re, struct, time
from collections import Counter

from common import *
import numpy as np
from dnf_resources import NAME_KEY, NPK_MAGIC, ImgArchive, read_npk, write_v2
from kit.config import PARTS
from merge import frames_id

CAR = re.match(r"coat/([a-z]+_coat)\d+a$", JOB["前景载体"])[1]


def write_shared_npk(entries):
    """同内容只存一份（和旧补丁同一写法）。"""
    unique, payloads = {}, []
    offset = 52 + 264 * len(entries)
    header = bytearray(NPK_MAGIC + struct.pack("<I", len(entries)))
    for name, payload in entries:
        if payload not in unique:
            unique[payload] = offset
            payloads.append(payload)
            offset += len(payload)
        raw = name.encode("utf-8")
        assert len(raw) < 256
        header += struct.pack("<II", unique[payload], len(payload))
        header += bytes(a ^ b for a, b in zip(raw.ljust(256, b"\0"), NAME_KEY))
    return bytes(header) + hashlib.sha256(header[:len(header) // 17 * 17]).digest() + b"".join(payloads)


def body_img(folder):
    images, meta, seen, missing, info = [], [], {}, [], []
    for i in range(N):
        im, _ = read_frame(folder, i)
        if im is None:
            missing.append(i)
            continue
        box, a = im.getbbox(), np.asarray(im)
        if not box or a[..., 3].min() == 255:
            raise SystemExit(f"文件 {i:04d}.png 是空图或没有透明背景，未打包。")
        vis = a[a[..., 3] > 0]
        info.append(dict(semi=int((vis[:, 3] < 255).sum()), colors=len(np.unique(vis[:, :3], axis=0)),
                         edge=box[0] == 0 or box[1] == 0 or box[2] == P.canvas or box[3] == P.canvas))
        crop = im.crop(box)
        images.append(crop)
        key = (box, hashlib.sha256(crop.tobytes()).digest())
        if key in seen:
            meta.append({"link": seen[key]})
        else:
            seen[key] = i
            meta.append(dict(x=box[0], y=box[1], canvas_width=P.canvas, canvas_height=P.canvas))
    if missing:
        raise SystemExit(f"还差 {len(missing)} 帧，未打包。缺的文件号：{missing}")
    return write_v2(images, meta), info


def blank(count, _made={}):
    if count not in _made:
        meta = [dict(x=0, y=0, canvas_width=P.canvas, canvas_height=P.canvas)] + [{"link": 0}] * (count - 1)
        _made[count] = write_v2([Image.new("RGBA", (1, 1))] * count, meta)
    return _made[count]


def front_img(folder):
    """前景层 img：第一个没内容的帧存 1×1 透明，后面没内容的帧都往前链接到它。第 0 帧也可以有前景。"""
    import front
    images, meta, used, empty = [Image.new("RGBA", (1, 1))] * N, [], {}, None
    for i in range(N):
        im = front.front_image(i, read_frame(folder, i)[0]) if i in front.FRAMES else None
        if im:
            box = im.getbbox()
            images[i], used[i] = im.crop(box), im
            meta.append(dict(x=box[0], y=box[1], canvas_width=P.canvas, canvas_height=P.canvas))
        elif empty is None:
            empty = i
            meta.append(dict(x=0, y=0, canvas_width=P.canvas, canvas_height=P.canvas))
        else:
            meta.append({"link": empty})
    return write_v2(images, meta), used


def is_carrier(path):
    return re.fullmatch(re.escape(P.prefix) + r"coat/(\(tn\))?" + CAR + r"\d+a\.img", path) is not None


def verify_front(target, folder, used):
    """从包里读皮肤和前景：前景逐像素对、空手与基础版相同、带全部武器与预览合成相同；其余层必须全空。"""
    import front
    raw, rows = index_npk(target)
    get = lambda n: ImgArchive(raw[rows[n][0]:rows[n][0] + rows[n][1]])
    def world(arc, i):
        w, f = Image.new("RGBA", (P.canvas, P.canvas)), arc.resolve(i)
        w.paste(arc.image(i), (f["x"], f["y"]))
        return w
    carriers = [n for n in rows if is_carrier(n)]
    others = {rows[n][:2] for n in rows if "/avatar/skin/" not in n and not is_carrier(n)}
    shown = sum(ImgArchive(raw[o:o + l]).image(i).getbbox() is not None for o, l in others for i in range(ImgArchive(raw[o:o + l]).count))
    skin, coat = get(f"{P.prefix}{P.body}.img"), get(f"{P.prefix}{JOB['前景载体']}.img")
    bad = dict(前景像素=[], 空手=[], 带武器=[])
    for i in range(N):
        im, f, s = read_frame(folder, i)[0], world(coat, i), world(skin, i)
        want = used.get(i) or Image.new("RGBA", im.size)
        if f.tobytes() != want.tobytes():
            bad["前景像素"].append(i)
        bare = s.copy()
        bare.alpha_composite(f)
        if bare.tobytes() != s.tobytes():
            bad["空手"].append(i)
        for k in overlay.weapons:
            a = front.compose(s, i, k, f)
            b = front.compose(im, i, k, used[i]) if i in used else overlay.compose(im, i, "new", k)
            if a.tobytes() != b.tobytes():
                bad["带武器"].append([i, k])
    return dict(载体img数=len(carriers), 载体内容份数=len({rows[n][:2] for n in carriers if rows[n][3] == N}), 帧数不同只清空的载体=sum(rows[n][3] != N for n in carriers), 有前景的帧=sorted(used), 其他隐藏层里意外可见的帧=shown,
                前景像素不一致的帧=bad["前景像素"], 空手与基础版不同的帧=bad["空手"], 带武器与预览不同=bad["带武器"], 比对过的带武器画面=N * len(overlay.weapons))


def collect(body, front=None):
    """覆盖范围和旧补丁一致：皮肤层放人物，同骨架的时装和转职附加层清空，别的骨架不动。"""
    game = globals()["game"]()
    rigs = {r["frame_count"] for r in read_npk(game / f"{P.pack}_avatar_skin.NPK")} - {N}
    entries, kinds, skipped = [], Counter(), Counter()
    packs = [(game / f"{P.pack}_avatar_{p}.NPK", f"{P.prefix}{p}/", "skin" if p == "skin" else "costume") for p in PARTS]
    packs += [(p, f"sprite/character/{P.cls}/{P.equipment}/growtype/", "growtype") for p in sorted(game.glob(f"{P.pack}_growtype*.NPK"))]
    for path, prefix, kind in packs:
        for r in read_npk(path):
            if not (r["path"].startswith(prefix) and r["frame_count"]):
                raise 人话(f"{path.name} 里有认不出的内容 {r['path']}，可能是游戏更新了，先别打包。")
            if r["frame_count"] in rigs:
                skipped[str(r["frame_count"])] += 1
                continue
            entries.append((r["path"], body if kind == "skin" else front if front and r["frame_count"] == N and is_carrier(r["path"]) else blank(r["frame_count"])))
            kinds[kind] += 1
    assert len({n for n, _ in entries}) == len(entries)
    return sorted(entries), kinds, skipped


def index_npk(path):
    raw, rows = path.read_bytes(), {}
    for r in read_npk(path):
        rows[r["path"]] = (r["offset"], r["length"], r["version"], r["frame_count"])
    return raw, rows


def verify(target, folder):
    """从磁盘重新读，所有皮肤 img 的每一帧贴回 500×500，和输入 PNG 比。"""
    raw, rows = index_npk(target)
    skins = {rows[n][:2] for n in rows if "/avatar/skin/" in n}
    bad_frames, bad_pixels, checked = set(), 0, 0
    for off, length in skins:
        arc = ImgArchive(raw[off:off + length])
        if arc.count != N:
            raise SystemExit(f"皮肤 img 帧数 {arc.count} ≠ {N}")
        for i in range(N):
            f, world = arc.resolve(i), Image.new("RGBA", (P.canvas, P.canvas))
            world.paste(arc.image(i), (f["x"], f["y"]))
            a, b = np.asarray(world), np.asarray(read_frame(folder, i)[0])
            diff = (a[..., 3] != b[..., 3]) | ((b[..., 3] > 0) & (a != b).any(-1))
            checked += 1
            if diff.any():
                bad_frames.add(i)
                bad_pixels += int(diff.sum())
    shown = 0
    for off, length in {rows[n][:2] for n in rows if "/avatar/skin/" not in n}:
        arc = ImgArchive(raw[off:off + length])
        shown += sum(arc.image(i).getbbox() is not None for i in range(arc.count))
    return dict(比对帧数=checked, 皮肤img份数=len(skins), 不一致帧=sorted(bad_frames), 不一致像素=bad_pixels, 隐藏层里意外可见的帧=shown)


def reread(name=None):
    """只回读已有的包, 不重打"""
    import front
    for f in [OUT / name] if name else [OUT / (STEM + t + ".NPK") for t in ("", "_front")]:
        if not name and f.name == STEM + ".NPK" and not f.is_file() and (OUT / (STEM + "_front.NPK")).is_file():
            print(f"{f.name} 没有出，这一版只有前景层包")
            continue
        if not f.is_file():
            raise 人话(f"还没有 {f.name}，先运行 打包。")
        c, fr = verify(f, NEW_FRAMES), "_front" in f.name
        if fr:
            c.pop("隐藏层里意外可见的帧"); c["前景层"] = verify_front(f, NEW_FRAMES, front_img(NEW_FRAMES)[1])
            x = c["前景层"]; ok = not c["不一致帧"] and not any(x[k] for k in ("其他隐藏层里意外可见的帧", "前景像素不一致的帧", "空手与基础版不同的帧", "带武器与预览不同"))
        else:
            ok = not c["不一致帧"] and not c["隐藏层里意外可见的帧"]
        print(f.name, "回读一致" if ok else "回读不一致：" + json.dumps(c, ensure_ascii=False), "sha256", hashlib.sha256(f.read_bytes()).hexdigest())
        if not ok:
            raise SystemExit(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("frames", nargs="?", default=str(NEW_FRAMES))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--front", action="store_true")
    ap.add_argument("--name")
    ap.add_argument("--reread", action="store_true")
    o = ap.parse_args()
    if o.reread:
        reread(o.name)
        raise SystemExit
    o.name = o.name or STEM + ("_front" if o.front else "") + ".NPK"
    t, out = time.time(), safe_out(o.out)
    if Path(o.name).name != o.name or not o.name.upper().endswith(".NPK"):
        raise SystemExit("--name 只写文件名，以 .NPK 结尾")
    target, record = out / o.name, out / (o.name + ".校验.json")
    record.unlink(missing_ok=True)
    body, info = body_img(o.frames)
    layer, used = front_img(o.frames) if o.front else (None, {})
    entries, kinds, skipped = collect(body, layer)
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(write_shared_npk(entries))
    check = verify(tmp, o.frames)
    if o.front:
        check.pop("隐藏层里意外可见的帧")
        extra = check["前景层"] = verify_front(tmp, o.frames, used)
        ok = not check["不一致帧"] and bool(used) and extra["载体内容份数"] == 1 and not any(extra[k] for k in ("其他隐藏层里意外可见的帧", "前景像素不一致的帧", "空手与基础版不同的帧", "带武器与预览不同"))
    else:
        ok = not check["不一致帧"] and not check["隐藏层里意外可见的帧"]
    if ok:
        tmp.replace(target)
    report = dict(通过=ok, 文件=rel(target if ok else tmp), sha256=hashlib.sha256((target if ok else tmp).read_bytes()).hexdigest(), 输入=rel(o.frames), 覆盖=dict(kinds), 别的骨架不动=dict(skipped),
                  回读=check, 帧指纹=frames_id(o.frames),
                  输入画面=dict(含半透明像素的帧=sum(x["semi"] > 0 for x in info), 单帧最多颜色=max(x["colors"] for x in info), 碰到画布边的帧=[i for i, x in enumerate(info) if x["edge"]]),
                  像素格式="ARGB8888 + zlib，无损", 说明="只做了离线校验，没有安装，也没有实机验证", 耗时秒=round(time.time() - t, 1))
    write_json(record, report)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    raise SystemExit(0 if ok else 1)
