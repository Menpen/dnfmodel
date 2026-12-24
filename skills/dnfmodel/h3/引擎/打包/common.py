"""打包几个命令共用. 原版只从本机 DNF 读, 输出只写到 工作区/角色/成品"""
import hashlib, json, os, sys
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")   # 省提交内存
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ctx import *
import origin, kitlink
from functools import lru_cache
origin.ensure(JOB)
P, source, overlay = kitlink.pack(JOB)
HERE = Path(__file__).resolve().parent
OUT0 = OUT
OLD_FRAMES = p(EXT["旧帧"]) if EXT.get("旧帧") else None      # 可选: 旧补丁帧目录, 对照页多一列
NEW_FRAMES = OUT0 / "帧"
OUT = OUT0 / "成品"
HINTS = P.data["review_frames"]
N = P.frames
STEM = CFG["包名"] + "_" + CFG["版本"]
COMMON = [n for n in CFG.get("常用", []) ]
SHORT = CFG.get("短GIF", COMMON)
TIMED = any(q.get("delay_ms") for q in HINTS.values())


def groups():
    """[(动作名, [文件序号...], {序号: 小段名})]，相邻同 action 的段合成一组。"""
    out = []
    for c in P.clips():
        name, idx = c.get("action") or c["name"], range(c["start"], c["end"] + 1)
        if not out or out[-1][0] != name:
            out.append((name, [], {}))
        out[-1][1].extend(idx)
        out[-1][2].update({i: c["name"] for i in idx})
    assert sorted(i for g in out for i in g[1]) == list(range(N))
    return out


def read_frame(folder, i):
    """返回 (图, 内容指纹)；文件不存在或还没写完时返回 (None, None)。"""
    path = Path(folder) / f"{i:04d}.png"
    try:
        import io
        data = path.read_bytes()
        im = Image.open(io.BytesIO(data)).convert("RGBA")
    except (OSError, SyntaxError, ValueError):
        return None, None
    if im.size != (P.canvas, P.canvas):
        raise SystemExit(f"{path} 尺寸是 {im.size}，应为 {P.canvas}×{P.canvas}")
    return im, hashlib.sha1(data).hexdigest()[:16]


def safe_out(path):
    path = Path(path).resolve()
    if not path.is_relative_to(WORK):
        raise 人话(f"只允许写到 {rel(WORK)} 里面，拒绝：{path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path, data):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(path)


def pts(i):
    """本帧全部握点; 双手帧有两个"""
    g = HINTS[str(i)].get("grip")
    return [] if not g else [tuple(p) for p in (g if isinstance(g[0], (list, tuple)) else [g])]
