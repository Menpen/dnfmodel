"""dnfmodel draw: the player's own Codex desktop app paints a picture when this session has no image tool of its own.

    dnfmodel draw --prompt P.txt --image A.png B.png --out C.png     one picture
    dnfmodel draw --list 出图清单.json                                 every picture of a list (style draw, sheet plan write one)

It uses the player's Codex allowance, about 30,000 tokens a picture. Every picture is asked for once: a failure is reported,
never repeated by itself, and a picture that exists is never drawn over. At most four are painted at the same time.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from .common import UserError, emit, env, read_json

AT_ONCE, WAIT, LIMIT = 4, 900, 16
NO_CODEX = ("这台电脑没有 Codex 桌面版，不能替你画。当前会话自己能出图就照提示词和附图画好，按要求的名字存进去；"
            "不能就请玩家装好并登录 Codex 桌面版。")
HEAD = ("Use your built-in image generation tool exactly ONCE, then save the result as {name} in the current directory. "
        "Do not draw it with code and do not post-process it. The attached images are Image 1, Image 2 and so on, in the order given.\n\n")


def codex():
    """The desktop app's own program first (the newest one), then whatever `codex` is on the PATH. None when there is none."""
    folder = Path(os.environ.get("LOCALAPPDATA") or ".") / "OpenAI" / "Codex" / "bin"
    found = sorted(folder.glob("*/codex.exe"), key=lambda p: p.stat().st_mtime) if folder.is_dir() else []
    other = None if found else shutil.which("codex")
    return [str(found[-1])] if found else [other] if other else None


def _run(command, cwd, log, text=None):
    """Run to the end with the output in a file. A program that is still going after WAIT seconds is closed with its children."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with open(log, "wb") as out:
        process = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE if text else subprocess.DEVNULL, stdout=out,
                                   stderr=subprocess.STDOUT, creationflags=flags)
        try:
            process.communicate(text.encode("utf-8") if text else None, timeout=WAIT)
            return True
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, creationflags=flags)
            process.kill()
            process.wait()
            return False


def _signed_in(program):
    try:
        r = subprocess.run([*program, "login", "status"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return True   # no answer is not a "no"
    return r.returncode == 0


def _why(program, text, finished):
    """One sentence for the player about a picture that did not come."""
    if not finished:
        return f"等了 {WAIT // 60} 分钟没有画完，已经停下"
    if re.search(r"usage limit|rate limit|quota|too many requests|\b429\b", text, re.I):
        return "Codex 的额度用完了，等额度恢复再画"
    if re.search(r"not logged in|\b401\b|unauthorized", text, re.I) or not _signed_in(program):
        return "Codex 没有登录，请玩家打开 Codex 桌面版登录"
    return "Codex 运行完了，但没有存下图片"


def is_picture(path):
    from PIL import Image
    try:
        with Image.open(path) as image:
            image.load()
        return True
    except (OSError, ValueError):
        return False


def _paint(program, job):
    out, text = job["out"], job["prompt"].replace("@OUT@", job["out"].name)
    if out.name not in text:
        text = HEAD.format(name=out.name) + text
    images = [part for image in job["images"] for part in ("-i", str(image))]
    command = [*program, "exec", "--skip-git-repo-check", "-s", "workspace-write", "-c", 'model_reasoning_effort="low"', *images, "--"]
    log, began = out.with_suffix(".log"), time.time()
    # A .cmd wrapper cuts an argument at its first line break, and Windows allows a command line of 32,767 characters.
    piped = Path(program[0]).suffix.lower() in (".cmd", ".bat") or len(text) > 20000
    try:
        finished = _run(command + ["-" if piped else text], out.parent, log, text if piped else None)
    except OSError as exc:
        return dict(out=env.rel(out), ok=False, why=f"Codex 打不开（{exc.strerror or type(exc).__name__}）")
    said = log.read_text("utf-8", errors="ignore")
    used = re.findall(r"tokens used\s*([\d,]+)", said)
    row = dict(out=env.rel(out), ok=is_picture(out), seconds=round(time.time() - began), log=env.rel(log),
               tokens=int(used[-1].replace(",", "")) if used else None)
    if not row["ok"]:
        row["why"] = "存下的文件打不开，已经删掉" if out.exists() else _why(program, said.replace(text, ""), finished)
        out.unlink(missing_ok=True)   # or the next run would take it for a finished picture
    return row


def check(jobs):
    names = [str(j["out"]).lower() for j in jobs]
    for job in jobs:
        for image in job["images"]:
            if not image.is_file():
                raise UserError(f"找不到附图：{image}")
        if not job["prompt"].strip():
            raise UserError(f"{job['out'].name} 的提示词是空的。")
        if job["out"].suffix.lower() != ".png" or names.count(str(job["out"]).lower()) > 1:
            raise UserError(f"{job['out'].name}：要存成 .png，而且每张名字不同。")


def run(jobs, say=None):
    """Paint every job {"prompt": text, "images": [Path], "out": Path} whose picture is not there yet. A row for each job."""
    check(jobs)
    todo = [j for j in jobs if not j["out"].exists()]
    rows = {id(j): dict(out=env.rel(j["out"]), ok=True, skipped=True) for j in jobs if j not in todo}
    if len(todo) > LIMIT:
        raise UserError(f"一次最多画 {LIMIT} 张，现在是 {len(todo)} 张。分几次来。")
    if todo:
        program = codex()
        if not program:
            raise UserError(NO_CODEX)
        (say or (lambda text: print(text, file=sys.stderr, flush=True)))(
            f"用玩家的 Codex 额度画 {len(todo)} 张，每张约 3 万 token，约 {2 + 3 * ((len(todo) - 1) // AT_ONCE)} 分钟起…")
        for job in todo:
            job["out"].parent.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(AT_ONCE) as pool:
            rows.update(zip(map(id, todo), pool.map(lambda j: _paint(program, j), todo)))
    return [rows[id(j)] for j in jobs]


def _text(path):
    try:
        return Path(path).read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise UserError(f"读不了提示词文件：{path}") from None


def listed(path):
    """The jobs of a 出图清单.json. Its paths count from the folder it is in, and pictures are only saved there."""
    path = Path(path).resolve()
    if not path.is_file():
        raise UserError(f"找不到出图清单：{path}")
    data = read_json(path)
    try:
        rows = [(r["提示词"], list(r["附图"]), r["存成"]) for r in data["要画的"]]
    except (KeyError, TypeError):
        raise UserError(f"{path.name} 不是出图清单。用 style draw 或 sheet plan 写出来的那份。") from None
    if any(Path(out).name != out for _, _, out in rows):
        raise UserError(f"{path.name}：“存成”只写文件名。")
    return [dict(prompt=_text(path.parent / text), images=[(path.parent / i).resolve() for i in images], out=path.parent / out)
            for text, images, out in rows]


def report(rows):
    lines = []
    for r in rows:
        if r.get("skipped"):
            lines.append(f"{r['out']}：已经有了，没有重画")
        elif r["ok"]:
            lines.append(f"{r['out']}：画好了，{r['seconds']} 秒" + (f"，{r['tokens'] / 1e4:.1f} 万 token" if r["tokens"] else ""))
        else:
            lines.append(f"{r['out']}：没画出来。{r['why']}。" + (f"记录在 {r['log']}" if r.get("log") else ""))
    if not all(r["ok"] for r in rows):
        lines.append("没有自动重试。处理好原因以后，原样再运行一次，只补没画出来的。")
    return "\n".join(lines)


def cmd_draw(a):
    if a.list and not (a.prompt or a.out or a.image):
        jobs = listed(a.list)
    elif a.prompt and a.out and not a.list:
        out = Path(a.out).resolve()
        if out.exists():
            raise UserError(f"{out} 已存在，不覆盖。用 --out 换个名字。")
        jobs = [dict(prompt=_text(a.prompt), images=[Path(i).resolve() for i in a.image or ()], out=out)]
    else:
        raise UserError("写 --prompt 提示词文件 --out 图.png（附图用 --image），或只写 --list 出图清单.json。")
    rows = run(jobs)
    emit(dict(ok=all(r["ok"] for r in rows), pictures=rows), a.json, report(rows))
    return 0 if all(r["ok"] for r in rows) else 1


def register(add):
    sp = add("draw", cmd_draw, "当前会话不能出图时，用玩家电脑上的 Codex 桌面版画图。用的是玩家的 Codex 额度，每张约 3 万 token，失败不自动重试")
    sp.add_argument("--prompt", help="提示词文件")
    sp.add_argument("--image", nargs="+", action="extend", help="附图，按图 1、图 2 的顺序")
    sp.add_argument("--out", help="存成哪个 .png，已有的不覆盖")
    sp.add_argument("--list", help="出图清单.json（style draw --prompts 和 sheet plan 会写），一次画完，最多 4 张同时画")
    return sp
