"""Screen-side support checks in native world coordinates, using clean RGBA composites.

Frame numbers are one-based. Class ranges are review candidates, never playback
orders. Only a matching visible original band enables a fixed-support comparison.
The caller handles skeleton fingerprint checks and evidence invalidation.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage


_GUNNER = ("gunner", 215)
_MAGE = ("mage", 174)
_PLANTED = ((1, 13), (14, 23), (25, 30), (35, 39), (41, 46), (51, 55), (77, 79))
_FLOAT_Y = {19: 0, 20: -1, 21: 0, 22: 1}


def blocks(cls, total):
    """Inclusive ranges to load together even if a project's source groups split them."""
    if (cls, total) == _GUNNER:
        return [(1, 13), (14, 23), (24, 55), (77, 79), (80, 103)]
    if (cls, total) == _MAGE:
        return [(1, 10), (11, 14), (15, 18), (19, 22)]
    return []


def _parts(mask, y, minimum=12):
    """Only use distinct, adequately supported 8-connected islands in the boot band."""
    labels, _ = ndimage.label(mask, np.ones((3, 3)))
    parts = []
    for i, (ys, xs) in enumerate(ndimage.find_objects(labels), 1):
        region = labels[ys, xs] == i
        if region.sum() < minimum or xs.stop - xs.start < 3:
            continue
        toe = np.flatnonzero(region[-1])
        parts.append(dict(x=(xs.start + xs.stop - 1) / 2, bottom=y + ys.stop - 1,
                          toe_x=xs.start + float(toe[0] + toe[-1]) / 2,
                          bounds=[xs.start, xs.stop - 1]))
    parts.sort(key=lambda p: p["x"])
    if len(parts) != 2 or parts[0]["bounds"][1] >= parts[1]["bounds"][0]:
        return None, None
    parts[0]["edge"], parts[1]["edge"] = parts[0]["bounds"][0], parts[1]["bounds"][1]
    return parts


def _edges(row):
    xs = np.flatnonzero(row)
    return [int(xs[0]), int(xs[-1])] if xs.size else None


def _waist(row):
    xs = np.flatnonzero(row)
    if not xs.size:
        return None
    run = max(np.split(xs, np.flatnonzero(np.diff(xs) > 1) + 1), key=len)
    return float(run[0] + run[-1]) / 2 if len(run) >= 10 else None


def _measure(im, start, dy, section, gun):
    # dy is removed from Y readings only. No X alignment, resampling or source edits.
    mask = im[..., 3] > 20
    band = mask[start + dy:]
    left, right = _parts(band, start)
    bottom = np.flatnonzero(band.any(axis=1))
    result = dict(left=left, right=right, span=None, depth=None, shin_span=None, waist_x=None,
                  edges=_edges(mask[section + dy]) if section is not None else None,
                  bottom=int(bottom[-1]) + start if bottom.size else None)
    if left:
        result.update(span=right["x"] - left["x"], depth=left["bottom"] - right["bottom"])
    if gun:
        # A single-row fringe of a long coat cannot stand for a shin.
        lshin, rshin = _parts(mask[367:370], 367, minimum=10)
        if lshin:
            result.update(shin_x=[lshin["x"], rshin["x"]], shin_span=rshin["x"] - lshin["x"])
        # Widest run through the waist is supporting context only, never a skeletal joint.
        result["waist_x"] = _waist(mask[291])
    return result


def _bottom(im):
    ys = np.flatnonzero((im[..., 3] > 20).any(axis=1))
    return int(ys[-1]) if ys.size else -1


def _same(a, b, start, da=0, db=0):
    """Fixed RGBA including colour. Ignore RGB in transparent pixels."""
    end = min(len(a) - da, len(b) - db)
    x, y = a[start + da:end + da], b[start + db:end + db]
    if x.shape != y.shape or not np.array_equal(x[..., 3], y[..., 3]):
        return False
    visible = x[..., 3] > 0
    return bool(visible.any() and np.array_equal(x[visible], y[visible]))


def _pair(a, b, mode):
    """Excess step = patch displacement minus original displacement, in pixels."""
    def excess(read):
        x, y, u, v = (read(row[side]) for side in ("original", "patch") for row in (a, b))
        return None if None in (x, y, u, v) else (v - u) - (y - x)

    p = dict(frames=[a["frame"], b["frame"]])
    for key in ("span", "shin_span", "waist_x", "bottom"):
        p[key] = excess(lambda m: m[key])
    for i, side in enumerate(("left", "right")):
        p[side] = dict(dx=excess(lambda m: m[side] and m[side]["toe_x" if mode == "hover" else "x"]),
                       dy=excess(lambda m: m[side] and m[side]["bottom"]),
                       edge=excess(lambda m: m["edges"][i] if m["edges"] else m[side] and m[side]["edge"]))
    return p


def _check(group, findings):
    rows, mode = group["rows"], group["mode"]
    frames = group["frames"]
    pairs = [_pair(a, b, mode) for a, b in zip(rows, rows[1:])]
    if mode in ("hover", "heel", "combat") and len(rows) > 2 and frames[-1] - frames[0] == 3:
        pairs.append(dict(_pair(rows[-1], rows[0], mode), seam=True))
    group["pairs"] = pairs
    if not pairs:
        return

    def add(check, fs, label, expectation, observed, magnitude, fix):
        findings.append(dict(check="support_" + check, frames=fs, label=label, expected=expectation,
                             actual=observed, severity="problem" if magnitude > 3 else "suggest", fix=fix))

    if mode == "heel":
        # Closely overlapped feet. Compare the near heel cross-section, never split the blob.
        if all(r[s]["edges"] for r in rows for s in ("original", "patch")):
            old, new = ([r[s]["edges"][0] for r in rows] for s in ("original", "patch"))
            motion = max(new) - min(new)
            if motion - (max(old) - min(old)) > 1:
                add("heel", frames, "近靴跟横摆", f"原版 y={group['section_y']} 左缘 x {old}",
                    f"同一截面补丁 x {new}，摆幅 {motion} 像素", motion, "固定前掌，复看后跟折角和靴筒。")
        return

    visible = [r for r in rows if all(r[s]["left"] for s in ("original", "patch"))]
    if mode == "walk":
        for r in visible:
            o, n = r["original"]["depth"], r["patch"]["depth"]
            if abs(o) >= 4 and abs(n - o) >= 3 and abs(n) < abs(o):
                add("walk_depth", [r["frame"]], "迈步高差不足", f"原版左底减右底 {o} 像素",
                    f"补丁为 {n} 像素", abs(n - o), "核对抬脚相和支撑脚，交叉相按画面复核。")
        return
    if len(visible) < 2:
        return

    # Keep adjacent evidence and the extreme displacement, even for gradual drift.
    choices = [p for p in pairs if p["left"]["dx"] is not None]
    for side in ("left", "right"):
        for axis in ("bottom", "toe_x" if mode == "hover" else "x"):
            def offset(r):
                return r["patch"][side][axis] - r["original"][side][axis]
            a, b = sorted((min(visible, key=offset), max(visible, key=offset)), key=lambda r: r["frame"])
            if a != b:
                choices.append(_pair(a, b, mode))
    if not choices:
        return
    fix = "分别核对两靴、胫骨和腰带，保留原版上身动作，勿复制整帧。"
    if mode in ("hover", "phase", "variant"):
        label = {"hover": "悬浮靴尖抽动", "phase": "移动射击同一步相", "variant": "两种射击同姿态"}[mode]
        expected = {"hover": "扣除原版整体升降，分别核对两靴尖和回环",
                    "phase": "只比相隔八帧的同相下肢", "variant": "原版两套射击同姿态支撑区相同"}[mode]
        if mode == "hover":
            fix = "按原版升降核对靴尖和膝位，保持双腿随躯干悬浮，保留飘带运动。"
        for side, name in (("left", "左"), ("right", "右")):
            def score(p):
                return max(abs(p[side]["dx"]), abs(p[side]["dy"]))
            peak = max(choices, key=score)
            if score(peak) > 1:
                vals = [r["patch"][side]["bottom"] for r in visible]
                ref = [r["original"][side]["bottom"] for r in visible]
                seam = "回环 " if peak.get("seam") else ""
                add(mode + "_" + side, [r["frame"] for r in visible], name + "靴" + label, expected,
                    f"{seam}{peak['frames']} {name}靴额外位移 ({peak[side]['dx']:+g}, {peak[side]['dy']:+g})，"
                    f"原版底线 {ref}，补丁 {vals}", score(peak), fix)
        return

    edge_flag = False
    if mode == "combat":
        for p in pairs:
            l, r = p["left"]["edge"], p["right"]["edge"]
            if l is not None and l * r > 0 and min(abs(l), abs(r)) > 1:
                add("edges", p["frames"], "双靴外缘同向滑动", f"原版 y={group['section_y']} 双侧固定",
                    f"左、右外缘分别横移 {l:+g}、{r:+g} 像素", max(abs(l), abs(r)), fix)
                edge_flag = True
                break

    flattened = [r for r in visible if abs(r["original"]["depth"]) >= 4 and abs(r["patch"]["depth"]) <= 1]
    if len(flattened) >= 2:
        r = flattened[0]
        add("depth", [x["frame"] for x in flattened], "两脚纵深被拉平",
            f"原版左底减右底 {r['original']['depth']} 像素",
            f"补丁高差 {[x['patch']['depth'] for x in flattened]} 像素",
            abs(r["original"]["depth"] - r["patch"]["depth"]), fix)

    def gap(p):
        return max(abs(p["span"]), abs(p["shin_span"] or 0))

    changes = [p for p in pairs if p["span"] is not None and gap(p) > 2]
    if not changes:
        # A slow change can accumulate without any individual large step.
        for key in ("span", "shin_span"):
            seen = [r for r in visible if all(r[s][key] is not None for s in ("original", "patch"))]
            if seen:
                def distance(r):
                    return r["patch"][key] - r["original"][key]
                a, b = sorted((min(seen, key=distance), max(seen, key=distance)), key=lambda r: r["frame"])
                p = _pair(a, b, mode)
                if gap(p) > 2:
                    changes.append(p)
                    break
    for p in changes:
        msg = f"靴距 {p['span']:+g}"
        if p["shin_span"] is not None:
            msg += f"，胫距 {p['shin_span']:+g}"
        add("stance", p["frames"], "站距变化", "原版双靴固定",
            f"额外变化 {msg} 像素，右靴横移 {p['right']['dx']:+g}", gap(p), fix)
    peak = max(choices, key=lambda p: max(abs(p["left"]["dx"]), abs(p["right"]["dx"])))
    l, r = peak["left"]["dx"], peak["right"]["dx"]
    if not edge_flag and max(abs(l), abs(r)) > 1 and (not changes or abs(peak["span"]) <= 2):
        msg = f"左、右靴横移 {l:+g}、{r:+g} 像素"
        if peak["waist_x"] is not None:
            msg += f"，腰部横截面额外移动 {peak['waist_x']:+g}"
        add("slide", peak["frames"], "双靴同向横滑" if l * r > 0 else "单靴横移",
            "原版两侧支撑区各自固定", msg, max(abs(l), abs(r)), fix)

    if mode == "fixed" and not changes:
        for a, b in zip(pairs, pairs[1:]):
            if a["left"]["dx"] is None or b["left"]["dx"] is None:
                continue
            for side, name in (("right", "右"), ("left", "左")):
                dx = a[side]["edge"]
                if abs(dx) >= 3 and dx == -b[side]["edge"]:
                    fs = a["frames"] + [b["frames"][-1]]
                    add("edge_flash", fs, name + "靴外缘闪动", "原版同侧靴缘固定",
                        f"{name}靴外缘瞬移 {dx:+g} 像素后回位", abs(dx), fix)
                    break

    peak = max(choices, key=lambda p: max(abs(p["left"]["dy"]), abs(p["right"]["dy"])))
    amplitude = max(abs(peak["left"]["dy"]), abs(peak["right"]["dy"]))
    bounce = [p for p in pairs if p["left"]["dy"] and p["left"]["dy"] == p["right"]["dy"]]
    if amplitude > 1 or len(bounce) >= 2:
        add("bounce", [r["frame"] for r in visible], "靴底上下跳动", "原版两侧底线各自固定",
            f"补丁左右靴底 {[(r['patch']['left']['bottom'], r['patch']['right']['bottom']) for r in visible]}",
            amplitude, fix)


def analyze(cls, total, orig, new):
    """Compare clean 500 × 500 RGBA arrays by player frame. All coordinates are screen-side."""
    profile = (cls, total)
    groups, missing, turns, findings = [], [], [], []
    data = dict(groups=groups, missing=missing, turns=turns, turn_evidence=[], alpha_gt=20)
    available = set(orig) & set(new)
    if not available:
        missing.append(dict(frames=sorted(set(orig) | set(new)), reason="没有成对原版和补丁"))
    elif set(orig) != set(new):
        missing.append(dict(frames=sorted(set(orig) ^ set(new)), reason="缺原版或补丁"))
    bad = [i for i in available if any(im is None or im.shape != (500, 500, 4) or _bottom(im) < 0
                                      for im in (orig[i], new[i]))]
    if bad:
        missing.append(dict(frames=sorted(bad), reason="空白或非原生 RGBA 帧"))
        available.difference_update(bad)

    def measure(mode, indices, start, verify, section=None):
        fs = [i for i in indices if i in available]
        if not fs:
            return
        if len(fs) < 2:
            missing.append(dict(frames=fs, reason=f"{mode} 缺少对照帧"))
            return
        offsets = _FLOAT_Y if mode == "hover" else {}
        fixed = all(_same(orig[fs[0]], orig[f], verify, offsets.get(fs[0], 0), offsets.get(f, 0))
                    for f in fs[1:])
        rows = []
        group = dict(mode=mode, frames=fs, source_fixed=fixed, from_y=start, verify_y=verify,
                     section_y=section, rows=rows, pairs=[])
        groups.append(group)
        if not fixed and mode not in ("walk", "heel"):
            missing.append(dict(frames=fs, reason="原版下肢像素与候选固定关系不符，未锁定"))
            return
        for f in fs:
            params = start, offsets.get(f, 0), section, profile == _GUNNER and mode in ("fixed", "variant")
            o, n = (_measure(images[f], *params) for images in (orig, new))
            rows.append(dict(frame=f, dy=offsets.get(f, 0), original=o, patch=n))
            if mode == "heel":
                if not o["edges"] or not n["edges"]:
                    missing.append(dict(frames=[f], reason="缺靴跟截面"))
            elif not o["left"] or not n["left"]:
                missing.append(dict(frames=[f], reason="双脚交叠、遮挡或分区不明，需看图"))
        _check(group, findings)

    if profile == _GUNNER:
        for lo in (31, 47):
            fs = [i for i in range(lo, lo + 4) if i in available]
            turns.extend(fs)
            if len(fs) >= 2:
                fixed = all(_same(orig[fs[0]], orig[f], 370) for f in fs[1:])
                data["turn_evidence"].append(dict(frames=fs, verify_y=370, source_fixed=fixed))
        for lo, hi in _PLANTED:
            measure("fixed", range(lo, hi + 1), 373, 370)
        for f in (26, 27, 28, 35):
            measure("variant", [f, f + 16], 373, 370)
        for f in range(80, 88):
            measure("phase", [f, f + 8, f + 16], 367, 367)
    if profile == _MAGE:
        measure("walk", range(1, 11), 366, 366)
        measure("heel", range(11, 15), 376, 376, 377)
        measure("combat", range(15, 19), 378, 368, 380)
        measure("hover", range(19, 23), 367, 357)

    # Unknown clips require matching pixels up through the lower shin. A heel
    # alone can remain planted during a knee bend or a pivot.
    # Never bridge absent frames or infer a loop from source order.
    rest = sorted(i for i in available if not any(lo <= i <= hi for lo, hi in blocks(cls, total)))
    run = []
    for f in rest:
        start = max(0, _bottom(orig[f]) - 18)
        if run and (f != run[-1] + 1 or not _same(orig[run[-1]], orig[f], min(previous, start))):
            if len(run) >= 2:
                measure("fixed", run, previous + 6, previous)
            run = []
        run.append(f)
        previous = start
    if len(run) >= 2:
        measure("fixed", run, previous + 6, previous)
    return dict(findings=findings, measurements=data)
