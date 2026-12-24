"""The new workflow from a recorded clip on (skills/dnfmodel/h3/引擎): a clip is landed with the job it was recorded with, the next
step printed after recording works as printed, and settings that do nothing are named.

No graphics card, game, model or network is needed: the clip is a dimmed film of a made-up sheet, the packing data are made up.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_dnfmodel_h3 import H3, Folder, inside, program  # noqa: E402

FILM = all(importlib.util.find_spec(m) for m in ("numpy", "scipy", "PIL", "av"))
#   A sheet of blocks, its picture for one window as `准备` draws it, and a film that is that picture 10 levels darker, as H3 makes it.
MADE_UP = """
import json, os, av, numpy as np
import control, calib, landing, record
from ctx import *
def sheet_of_blocks():
    a = np.zeros((30, 14, 4), np.uint8); a[..., 3] = 255
    for k, c in enumerate([(250, 246, 240), (200, 60, 50), (60, 90, 180), (40, 36, 44), (230, 190, 160)]): a[k * 6:k * 6 + 6, :, :3] = c
    return a
def prepare(w, h):
    (OUT / '任务').mkdir(parents=True, exist_ok=True)
    control.pic(sheet('正面'), OUT / '任务' / '01_A.png', w, h)
    jsave(OUT / '任务' / '01待机.json', dict(name='01待机', w=w, h=h, z=control.Z, A='01_A.png', back='01_back.png', motion='01_motion.mp4', org={}, spans=[]))
def film(name):
    a = np.array(Image.open(OUT / '任务' / '01_A.png').convert('RGB')); a = np.clip(a.astype(int) - 10, 0, 255).astype(np.uint8); f = OUT / '录像' / name; f.parent.mkdir(exist_ok=True)
    c = av.open(str(f), 'w'); s = c.add_stream('libx264', rate=24); s.width, s.height, s.pix_fmt, s.options = a.shape[1], a.shape[0], 'yuv444p', {'crf': '4'}
    for _ in range(9): [c.mux(p) for p in s.encode(av.VideoFrame.from_ndarray(a, format='rgb24'))]
    [c.mux(p) for p in s.encode()]; c.close(); return f
for t in ('正面', '背面'):
    f = OUT / '定妆' / (t + '.png'); f.parent.mkdir(parents=True, exist_ok=True); Image.fromarray(sheet_of_blocks()).save(f)
say = lambda x: print(json.dumps(x, ensure_ascii=False))
"""


@unittest.skipUnless(FILM, "needs numpy, scipy, Pillow and av")
class Recorded(Folder):
    def setUp(self):
        super().setUp()
        program(self.home, "新建", "甲", "--职业", "女法师", "--英文", "my_role")

    def run_inside(self, code):
        return inside(self.home, MADE_UP + code, XGY_ROLE="甲")

    def test_a_clip_keeps_the_job_it_was_recorded_with(self):
        """Record, give the figure more room, prepare again, land with colour matching: used to end in a broadcast error."""
        redrawn, kept, matched, alone, wrong = self.run_inside("""
prepare(32, 48); F = record.Files('01待机', 1); film(F.M.name); jsave(F.J, record.mark(F)['任务']); mark = lambda: record.mark(F)['记号']; before = mark(); same = mark() == before
A = OUT / '任务' / '01_A.png'; b = A.read_bytes(); A.write_bytes(b + b'-'); say(dict(same=same, redrawn=mark() != before)); A.write_bytes(b)
prepare(48, 56); m = landing.task_of('01', '1'); landing.fits('01', '1', m)
say(dict(old=[m['w'], m['h']], now=[task('01待机')[k] for k in 'wh'], again=mark() != before))
cal, t = calib.fit(F.M, m); say(dict(text=t, white=[round(float(v)) for v in cal(np.full((1, 1, 3), (240., 236., 230.)))[0, 0]]))
film('01_s2.mp4'); prepare(32, 48); m = landing.task_of('01', '2'); say(dict(pictures=len(list(calib.refs(dict(m, w=48, h=56))))))
try: landing.fits('01', '2', m); say(dict(error=''))
except SystemExit as e: say(dict(error=str(e)))
""")
        self.assertEqual(redrawn, dict(same=True, redrawn=True), "another picture of the same size is a new job, too")
        self.assertEqual(kept, dict(old=[32, 48], now=[48, 56], again=True), "the clip's own window, and a new job is encoded anew")
        self.assertRegex(matched["text"], r"和定妆的色差 \d+ → \d")
        self.assertGreaterEqual(min(matched["white"]), 236, "white comes back")
        self.assertEqual(alone, dict(pictures=0), "a picture drawn for another window is no reference")
        self.assertRegex(wrong["error"], r"按 48×56 的窗口录的，任务文件现在是 32×48.*新工艺\.cmd 准备 甲 01$")

    def test_the_next_step_after_recording_works_as_printed(self):
        """`落格 甲` without numbers takes what is recorded and not landed yet, once."""
        code = """
import contextlib, io, pickle, importlib.util as U
q = U.spec_from_file_location('entry', ROOT / '新工艺.py'); entry = U.module_from_spec(q); q.loader.exec_module(entry)
prepare(32, 48); film('01_s20261222.mp4'); film('02_s20261222.mp4'); jsave(record.queue_file(), [['01', '20261222']])
b = io.StringIO()
with contextlib.redirect_stdout(b): record.resume()
first = entry.takes('甲', False)
for no, s in first[:1]:
    (OUT / '落格').mkdir(exist_ok=True); pickle.dump(dict(p={1: 0}, 录像=landing.file_id(landing.recording(no, s)), 做法=landing.recipe()), open(OUT / '落格' / f'{no}_s{s}.pkl', 'wb'))
second = entry.takes('甲', False); CFG['落格']['灰底同色'] = 1
say(dict(said=b.getvalue(), first=first, second=second, changed=entry.takes('甲', False)))
"""
        r, = self.run_inside(code)
        self.assertRegex(r["said"], r"下一步：新工艺\.cmd 落格 甲（")
        one, two = ["01", "20261222"], ["02", "20261222"]
        self.assertEqual((r["first"], r["second"], r["changed"]), ([one, two], [two], [one, two]), "landed once, again after a setting changed")

    def test_a_segment_without_a_job_names_a_command_that_exists(self):
        r, = self.run_inside("""
try: task('05驱散')
except SystemExit as e: say(dict(error=str(e)))
""")
        self.assertRegex(r["error"], r"新工艺\.cmd 准备 甲 05$")
        said = program(self.home, "准备", "甲", "05", ok=None)
        self.assertNotRegex(said.stdout + said.stderr, r"没有编号|不认识|--段")

    def test_renaming_a_segment_keeps_the_old_job_and_prepares_the_new_one_once(self):
        r, = self.run_inside("""
jobs = OUT / '任务'
jsave(jobs / '01A.json', dict(name='01A'))
SEGS['分段'] = {'01B': {'帧': [0, 1]}}
legacy = task('01B')['name']
made = []
def make(k):
    made.append(k)
    jsave(jobs / (k + '.json'), dict(name=k))
    (jobs / (k + '.txt')).write_text(k, 'utf-8')
control.make = make
record.plan([('01', 1), ('01', 2)])
say(dict(legacy=legacy, made=made, old=task('01A')['name'], new=task('01B')['name']))
""")
        self.assertEqual(r, dict(legacy="01A", made=["01B"], old="01A", new="01B"))

    def test_a_port_taken_at_the_last_moment_is_replaced(self):
        r = self.run_inside("""
import contextlib, backend
def fake(times):
    left = [times]
    @contextlib.contextmanager
    def go(*a):
        if left[0]: left[0] -= 1; raise backend.被抢('ComfyUI 没能启动。')
        yield 'up'
    return go
for times in (2, 3):
    backend._run = fake(times)
    try:
        with backend.run('E', {}, []) as b: say(dict(result=b))
    except backend.被抢: say(dict(result='leaked'))
    except SystemExit as e: say(dict(result=str(e)))
""")
        self.assertEqual([x["result"] for x in r], ["up", "✗ ComfyUI 没能启动。"])


class FrontLayer(Folder):
    def test_selected_frames_do_not_all_count_as_over_the_limit(self):
        r, = inside(self.home, """
import contextlib, io, json, runpy, sys, types
from paths import ENG
sys.modules['ctx'] = types.ModuleType('ctx')
sys.modules['front'] = types.SimpleNamespace(idle=lambda: [], FRAMES=[], front_image=lambda *a: None,
    stats=lambda i,*a: {'test': [i, 0, 0, 0]}, native_relation=types.SimpleNamespace(cache_clear=lambda: None))
data = sys.modules['common'] = types.ModuleType('common')
data.overlay = types.SimpleNamespace(weapons={'test': {'label': '剑'}})
data.NEW_FRAMES, data.read_frame = '.', lambda folder, i: (object(), None)
b = io.StringIO()
with contextlib.redirect_stdout(b):
    runpy.run_path(str(ENG / '补职业' / '查前景.py'))
print(json.dumps(dict(summary=b.getvalue().splitlines()[0])))
""", "甲", "--weapon", "all", "--帧", "0,29,30")
        self.assertRegex(r["summary"], "查了 3 帧.*超过 29 格的 1 帧")

    def idle(self, **front):
        """`引擎/打包/front.py` with made-up packing data: five frames, held in 0 to 3."""
        code = f"""
import json, sys, types, functools
sys.path.insert(0, {str(H3 / '引擎' / '打包')!r})
c = types.ModuleType('common'); sys.modules['common'] = c
c.__dict__.update(CFG={{'前景层': json.loads(sys.argv[1])}}, N=5, lru_cache=functools.lru_cache, HINTS={{str(i): dict(grip=[1, 1] if i < 4 else None) for i in range(5)}})
import front; print(json.dumps(front.idle(), ensure_ascii=False))
"""
        return inside(self.home, code, json.dumps(front, ensure_ascii=False))[0]

    def test_a_setting_for_one_frame_that_does_nothing_is_named(self):
        near, far = "握点附近照原版", "没压在身上的都放到身后"
        one = {"2": {"延伸": 0}, "3": {"清碎": 14}}
        self.assertEqual(self.idle(帧="握着的", 规则=near, 单帧=one), [])
        self.assertEqual(self.idle(帧="握着的", 规则=far, 单帧={"3": {"清碎": 14}}), [])
        said, = self.idle(帧="握着的", 规则=far, 单帧=one)
        self.assertRegex(said, r"单帧”里 2 帧的“延伸”不起作用.*握点附近照原版")
        said, = self.idle(帧=[2], 规则=near, 单帧=one)
        self.assertRegex(said, r"单帧”里的 3 帧不在“帧”的名单里")
        said, = self.idle(帧="全部", 规则=near, 单帧={"4": {"延伸": 3}})
        self.assertRegex(said, r"4 帧的“延伸”不起作用.*没有登记握点")


if __name__ == "__main__":
    unittest.main()
