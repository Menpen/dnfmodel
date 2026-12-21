"""Re-run 23 frozen checks without embedding local or copyrighted assets.

Run with --audit <folder with the frozen HTML, index and expected values>
and --workspace <corresponding pre-repair workspace with the imported sheets>.
Optional --runtime points at a built or installed skill runtime directory.
"""
import argparse
import hashlib
from pathlib import Path
import base64
import io
import json
import os
import sys
from functools import lru_cache
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from PIL import Image

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--audit", type=Path, required=True)
p.add_argument("--workspace", type=Path, required=True)
p.add_argument("--runtime", type=Path, default=Path(__file__).resolve().parents[1])
p.add_argument("--report", type=Path)
a = p.parse_args()
sys.path.insert(0, str(a.runtime / "scripts"))
from dnfmodel import support, matte
ORACLE = a.audit
doc = (ORACLE / "审片台.html").read_text(encoding="utf8")
pixels = json.JSONDecoder().raw_decode(doc, doc.index(",pixels={") + len(",pixels="))[0]
del doc
tests = json.loads((ORACLE / "样例复现结果.json").read_text(encoding="utf8"))["tests"]
reference = {x["name"]: x["expected"] for x in tests}

def frames(k, ids, layer):
    @lru_cache(maxsize=5)
    def unpack(f):
        webp = base64.b64decode(pixels[f"{k}-{f}"][layer][1])
        return np.asarray(Image.open(io.BytesIO(webp)).convert("RGBA"))
    class LazyDict(dict):
        def __getitem__(self, key):
            return unpack(key)
    return LazyDict.fromkeys(ids)

def check(k, cls, n, ids):
    a, b = (frames(k, ids, layer) for layer in (2, 3))
    return support.analyze(cls, n, a, b), support.analyze(cls, n, a, a)

def group(result, mode, f):
    return next(g for g in result["measurements"]["groups"] if g["mode"] == mode and f in g["frames"])

def read(result, mode, f, side="patch"):
    return next(row[side] for row in group(result, mode, f)["rows"] if row["frame"] == f)

def hits(result, ids, check=None):
    return [x for x in result["findings"] if set(ids).intersection(x["frames"]) and
            (check is None or x["check"] == check)]

out = []
def record(name, value, findings, require=True, extra=True):
    expected = reference[name]
    ok = value == expected and bool(findings) == require and extra
    out.append(dict(name=name, expected=expected, observed=value, passed=ok,
                    expected_finding=require, findings=findings))

gun, source = check(5, "gunner", 215, [*range(1, 56), *range(77, 104)])
for lo, hi in ((1, 13), (14, 23), (25, 30), (35, 39), (41, 46), (51, 55), (77, 79)):
    g = group(gun, "fixed", lo)
    # A single distinct original region is equivalent to every original matching the first.
    value = 1 if g["source_fixed"] else None
    record(f"伊法原版站定 {lo}–{hi}", value, hits(source, g["frames"]), False,
           g["verify_y"] == 370 and g["frames"] == list(range(lo, hi + 1)))
turns = gun["measurements"]["turn_evidence"]
free = [*range(31, 35), *range(47, 51)]
record("伊法转身应放行换脚", not turns[0]["source_fixed"], hits(gun, free), False,
       gun["measurements"]["turns"] == free and len(turns) == 2 and not turns[1]["source_fixed"])
record("伊法平射双靴中心", [[read(gun, "fixed", f)[s]["x"] for s in ("left", "right")] for f in (27, 28, 29)],
       hits(gun, [27, 29], "support_slide"))
record("伊法背向下压右靴中心", [read(gun, "fixed", f)["right"]["x"] for f in (53, 54)],
       hits(gun, [53, 54], "support_stance"))
record("伊法移动射击同相右靴底", [read(gun, "phase", f)["right"]["bottom"] for f in (83, 91, 99)],
       hits(gun, [91], "support_phase_right"))
record("伊法第 91 帧总脚线相同", [read(gun, "phase", 91, s)["bottom"] for s in ("original", "patch")],
       hits(gun, [91], "support_phase_right"))

klee, floating = check(8, "mage", 174, range(11, 23))
nahida, _ = check(18, "mage", 174, range(11, 23))
record("可莉靴跟闪动", [read(klee, "heel", f)["edges"][0] for f in range(11, 15)],
       hits(klee, range(11, 15), "support_heel"))
record("纳西妲战斗站姿双侧外缘", [read(nahida, "combat", f)["edges"] for f in range(15, 19)],
       hits(nahida, [15, 18], "support_edges"))
for result, name, alert in ((floating, "原版悬浮右脚固定", False), (klee, "可莉悬浮右脚抽动", True),
                            (nahida, "纳西妲悬浮微动保留", False)):
    fs = range(19, 23)
    toes = [read(result, "hover", f)["right"] for f in fs]
    record(name, [[p["toe_x"], p["bottom"]] for p in toes],
           hits(result, fs, "support_hover_right" if alert else None), alert)

raiden, _ = check(2, "swordman_at", 246, range(1, 5))
record("雷电将军待机两靴底同步上跳", [[read(raiden, "fixed", f)[s]["bottom"] for s in ("left", "right")]
                               for f in range(1, 5)], hits(raiden, [1, 2], "support_bounce"))
kuki, _ = check(11, "thief", 176, range(1, 13))
record("久岐忍待机右靴外缘", [read(kuki, "fixed", f)["right"]["edge"] for f in (10, 11, 12)],
       hits(kuki, [11], "support_edge_flash"))
wanderer, _ = check(7, "mage_at", 181, range(9, 19))
record("流浪者待机纵深丢失", [[read(wanderer, "fixed", 9, s)[side]["bottom"] for side in ("left", "right")]
                       for s in ("original", "patch")], hits(wanderer, [9], "support_depth"))

extra = dict(turn_47_50=turns[1], no_false_heel=not hits(nahida, range(11, 15)),
             phase_87_95_103=hits(gun, [103], "support_phase_right"),
             cross_variant=hits(gun, [27], "support_variant_right"))

record("素材与视图", [len(pixels),sum(map(len,pixels.values()))], [], False)
roles = json.loads((ORACLE / "复查索引.json").read_text(encoding="utf8"))["roles"]
for k, lo, hi in ((3,5,12), (6,1,4)):
    project = roles[k-1]["v"]
    frozen = frames(k, range(lo,hi+1), 3)
    native = {i-1:frozen[i] for i in range(lo,hi+1)}
    files = {s:a.workspace / "output" / (project+"_v01") / "native_frames" / f"{s:04d}.png" for s in native}
    for s, im in native.items():
        with Image.open(files[s]) as src:
            if not np.array_equal(im[...,3], np.asarray(src.convert("RGBA"))[...,3]):
                raise ValueError(f"{project} 帧 {s+1} 与封存样例不符")
    rows = matte.series(native, matte.placements(a.workspace, project),
                        {s:hashlib.sha1(f.read_bytes()).hexdigest()[:16] for s,f in files.items()})
    if k == 3:
        hits = [pt for pt in rows[6]["points"] if (pt["x"],pt["y"]) == (254,318)
                and pt.get("background_hits",0) >= 6]
        record("莱欧斯利靴边不透明亮点", native[6][318,254].tolist(), hits,
               extra=rows[6]["review"] and rows[7]["review"])
    else:
        hits = [pt for pt in rows[0]["points"] if (pt["x"],pt["y"]) == (219,251)
                and pt["opens"] and pt["kind"] == "gap"]
        record("克洛琳德发缝四像素实心后仅余一点", [native[s][249:253,219,3].tolist() for s in (0,3)],
               hits, extra=rows[0]["review"])
if len(out) != 23 or len(reference) != 23 or {t["name"] for t in out} != set(reference):
    raise ValueError("回归样例数量或名称不符")
report = dict(total=len(out), passed=sum(t["passed"] for t in out), tests=out, extra=extra)
if a.report:
    a.report.write_text(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf8")
print(report["passed"], "/", report["total"], [t["name"] for t in out if not t["passed"]])
if report["passed"] != report["total"] or not all(extra.values()):
    raise SystemExit(1)
