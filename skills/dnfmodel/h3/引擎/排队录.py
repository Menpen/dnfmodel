"""排队录: 别的角色正在录时, 这个排在后面, 轮到了自动开始. 先来先录, 一次排的几段连着录完. 录制本身全用 record.py, 这里只管等.
排着的角色各有一个 工作区/角色/排队中.json, 里面是登记时间; 等的进程每秒碰它一下, 半分钟没碰 = 进程没了(关机, 被结束), 不算数.
暂停 会删掉这些文件, 文件没了就不再等: 要显卡时, 排着的不会趁空自己开始. 之后用 继续 接着录"""
import os,sys
from pathlib import Path
if sys.argv[1:2]==['_等']: import json; _f=Path(sys.argv[2]); os.environ.update(json.loads(_f.read_text('utf-8'))); _f.unlink()      # 见 detach.py. 要抢在 paths 之前
import paths
from paths import *
import record as r,mem,time
def slot(): return WORK/r.NAME/'排队中.json'
def line():
    """正在排队的角色, 先来的在前"""
    L=[]
    for f in WORK.glob('*/排队中.json'):
        try:
            if f.stat().st_mtime>time.time()-30: L.append((jload(f)['登记'],f.parent.name))
        except (OSError,ValueError,KeyError): pass
    return [n for _,n in sorted(L)]
def stop():
    """叫停所有排着的 -> 是哪几个(正在录的那个不算, 它录完当前段自己停)"""
    L=[n for n in line() if n!=(r.running() or {}).get('角色')]
    for f in WORK.glob('*/排队中.json'): paths._等(lambda:f.unlink(missing_ok=True))
    return L
def turn(gap=1):
    """等到轮到自己 -> True; 被叫停 -> False"""
    while not r.FLAG.exists():
        try: os.utime(slot())
        except FileNotFoundError: return False
        except OSError: pass      # 别的进程正好在读它, 下一秒再碰
        if line()[:1]==[r.NAME] and not r.running() and not mem.holder(): t=time.time()+600; os.utime(slot(),(t,t)); return True      # 到 record 登记“在录”还要几秒, 多记 10 分钟, 免得后一个以为没人
        time.sleep(gap)
    return False
def main(jobs=None,again=False):
    """jobs 不写 = 接着录上次剩下的"""
    d=r.running(); q=line(); more=jobs is None; t=time.time()
    if not d and not q: return r.resume(True) if more else r.background(jobs,again)
    if (d or {}).get('角色')==r.NAME or r.NAME in q: raise 人话(f'{r.NAME} 已经在录或者在排队了。看进度：新工艺.cmd 进度 {r.NAME}')
    if r.FLAG.exists(): raise 人话('刚要求过暂停，显卡要让出来，这次没有排队。等它停下，再运行同一条命令。')
    todo=r.plan(r.queued() if more else jobs,again or more); front='、'.join(dict.fromkeys([*([d['角色']] if d else []),*q]))
    if not todo: print('没有要录的段。'); return 0
    import detach; jsave(r.queue_file(),todo); jsave(slot(),dict(登记=t)); m=slot().stat().st_mtime_ns; r.prog(结果='排队',出错='',现在=None,**({} if more else dict(开始=t,总数=len(todo),完成=[])))
    far=detach.start([sys.executable,'-X','utf8','-u',Path(__file__).resolve(),'_等',detach.pack(WORK/r.NAME/'排队启动.json')])
    while slot().is_file() and slot().stat().st_mtime_ns==m:
        if time.time()-t>40: slot().unlink(); raise 人话(f'排队没有启动起来，没有录。等 {front} 录完再运行同一条命令。')
        time.sleep(.2)
    print(f'{r.NAME} 的 {len(todo)} 段排在 {front} 后面，轮到了自动开始。'+('关掉这个窗口和对话都不影响，电脑别关机。' if far else '请不要关掉这个窗口。')+f'\n看进度：新工艺.cmd 进度 {r.NAME}    全部停下：新工艺.cmd 暂停'); return 0
if __name__=='__main__':
    try: sys.exit(r.away() if turn() else r.prog(结果='暂停') and 0)
    finally: slot().unlink(missing_ok=True)
