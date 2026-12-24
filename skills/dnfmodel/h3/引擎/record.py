"""录制: 每段 E 编码 -> S 采样 -> D 解码, 各用独立后端进程, 已有中间文件自动跳过(断点续跑). 每段最多 3 个种子.
父进程排队列, 子进程(record.py _跑)做一段; 看门狗停下或崩溃最多自动续 3 次.
后台录: background() 把队列交给一个独立进程(record.py _后台), 命令马上返回, 关掉窗口和对话都不断. 进度用 status() 看, 输出在 工作区/角色/录制.log"""
import os,sys
if len(sys.argv)>2 and sys.argv[1]=='_后台': import json; os.environ.update(json.loads(open(sys.argv[2],encoding='utf-8').read()))      # 独立进程不一定带着原来的环境变量, 要抢在 paths 之前
from paths import *
import mem,backend,time,shutil,subprocess
NAME=os.environ.get('XGY_ROLE',''); FLAG=WORK/'暂停.flag'; STATE=WORK/'录制状态.json'; MAXSEED=3; SEED=20261222; SINK=None      # SINK: 后台录时的日志文件
BUSY=('内存不够','重活','正在用显卡','显存不够')      # 等一等可能就好的毛病. 后台录时每分钟再试, 最多等半小时
def ctx():
    import ctx as c; return c
class Files:
    def __init__(s,k,seed): c=ctx(); s.k,s.no,s.seed=k,k[:2],str(seed); s.R=c.OUT/'录像'; s.C=s.R/f'{s.no}.cond.pt'; s.L=s.R/f'{s.no}_s{seed}.lat.pt'; s.M=s.R/f'{s.no}_s{seed}.mp4'; s.K,s.J=s.C.with_suffix('.json'),s.M.with_suffix('.json')      # 编码、录像各自是照哪份任务做的
def seeds(no):
    """这段已经用过的种子: 账本 + 已有录像"""
    c=ctx(); u=set(); f=c.OUT/'账本.tsv'
    if f.is_file(): u|={x[2] for x in(l.split('\t') for l in f.read_text('utf-8').splitlines()) if len(x)>2 and x[1]==no}
    for d in[c.OUT/'录像',c.RD/'录像',*(p(x) for x in c.EXT.get('录像',[]))]: u|={q.stem.split('_s')[1] for q in Path(d).glob(f'{no}_s*.mp4')}
    return u
def mark(F):
    """这段任务现在的样子: 窗口、提示词、参考图、控制视频. 有一样变了, 以前的编码就不能再用. 录好以后存在录像旁边(连参考图), 落格和校色都照录的时候的来"""
    import hashlib,base64; c=ctx(); m=c.task(F.k); h=hashlib.sha256(json.dumps(m,sort_keys=True,ensure_ascii=False).encode()); b=lambda n:f.read_bytes() if (f:=c.asset('任务',n)) else b''
    for n in(f'{F.k}.txt',*(Path(m[x]).name for x in('A','back','motion'))): h.update(b(n))
    return dict(记号=h.hexdigest()[:16],任务=dict(m,图={x:base64.b64encode(q).decode() for x in(('A','back') if m.get('pic2') else ('A',)) if (q:=b(Path(m[x]).name))}))
def graph(stage,F):
    c=ctx(); m=c.task(F.k); W=jload(ENG/'模板/工作流.json'); g={}; D=c.OUT/'任务'
    if stage=='E':
        for k in('2','3','5','6','7','8'): g[k]=W[k]
        t=next((d/f'{F.k}.txt' for d in[c.OUT/'任务',c.RD/'任务',*(p(x) for x in c.EXT.get('任务',[]))] if (d/f'{F.k}.txt').is_file()),None); backend.IN.mkdir(parents=True,exist_ok=True)
        for x in('A','back','motion'):
            f=D/Path(m[x]).name
            if not f.is_file(): raise 人话(f'段 {F.k} 缺参考文件 {f.name}。先运行：新工艺.cmd 准备 {NAME} {F.no}')
            shutil.copyfile(f,backend.IN/f'cur_{Path(m[x]).name}')
        g['5']['inputs']['image']='cur_'+Path(m['A']).name; g['7']['inputs']['file']='cur_'+Path(m['motion']).name
        if m['pic2']: g['9']={'class_type':'LoadImage','inputs':{'image':'cur_'+Path(m['back']).name}}
        g['6']['inputs'].update({'prompt':t.read_text('utf-8').strip(),'width':m['w']*m['z'],'height':m['h']*m['z'],'length':m['T'],**({'ref_images.ref_image_1':['9',0]} if m['pic2'] else {})}); g['40']={'class_type':'H3SaveCond','inputs':{'cond':['6',0],'latent':['6',1],'path':str(F.C)}}
    if stage=='S':
        for k in('1','10','12','13','14','15','16'): g[k]=W[k]
        g['41']={'class_type':'H3LoadCond','inputs':{'path':str(F.C)}}; g['13']['inputs']['conditioning']=['41',0]; g['16']['inputs']['latent_image']=['41',1]; g['12']['inputs']['noise_seed']=int(F.seed)
        g['25']={'class_type':'ModelAttentionBackend','inputs':{'model':g['10']['inputs']['model'],'attention':'comfy kitchen attention'}}; g['10']['inputs']['model']=['25',0]; g['42']={'class_type':'H3SaveLat','inputs':{'latent':['16',0],'path':str(F.L)}}
    if stage=='D':
        for k in('3','17','19','20'): g[k]=W[k]
        g['43']={'class_type':'H3LoadLat','inputs':{'path':str(F.L)}}; g['17']['inputs']['samples']=['43',0]; g['20']['inputs']['filename_prefix']=f'cur_{F.no}_s{F.seed}'
    return g
def note(**k):
    f=ctx().OUT/'录制记录.jsonl'; f.parent.mkdir(parents=True,exist_ok=True)
    with open(f,'a',encoding='utf-8') as h: h.write(json.dumps(dict(时间=time.strftime('%Y-%m-%d %H:%M:%S'),**k),ensure_ascii=False)+'\n')
def one(no,seed):
    """子进程: 做一段"""
    c=ctx(); k=c.seg(no); F=Files(k,seed); F.R.mkdir(parents=True,exist_ok=True); P=[]
    if F.M.is_file(): return
    w=mark(F); old=jload(F.K) if F.K.is_file() and F.C.is_file() else None
    if old and old['记号']!=w['记号']: print(f'  {k} 重新准备过，从头编码',flush=True); [x.unlink(missing_ok=True) for x in(F.C,F.K,*F.R.glob(f'{F.no}_s*.lat.pt'))]
    t=mem.take(f'录制 {NAME} {k}',P); led=c.OUT/'账本.tsv'
    try:
        with backend.shared_lock():
            for st,need in(('E',not F.C.exists() and not F.L.exists()),('S',not F.L.exists()),('D',True)):
                if not need: continue
                jsave(STATE,dict(角色=NAME,段=k,种子=F.seed,步骤=dict(E='编码',S='采样（最久）',D='出视频')[st],开始=time.strftime('%H:%M:%S'),pid=os.getpid()))
                if st=='S':
                    with open(led,'a',encoding='utf-8') as h: h.write('\t'.join([time.strftime('%Y-%m-%d %H:%M:%S'),no,F.seed])+'\n')
                mem.LOW[:]=[99,99]
                with backend.run(st,t,P) as b: out,sec,gm=backend.submit(b,graph(st,F))
                if st=='D':
                    f=[x for x in out['20'].get('images',[])+out['20'].get('video',[]) if x['filename'].endswith('.mp4')][0]; q=F.M.with_suffix('.tmp'); shutil.move(backend.OUTD/f['subfolder']/f['filename'],q); jsave(F.J,(jload(F.K) if F.K.is_file() else w)['任务'],None); os.replace(q,F.M)
                if st!='D' and not (F.C if st=='E' else F.L).is_file(): raise 人话(f'{k} 的中间文件没有写出来，请重跑。')
                if st=='E': jsave(F.K,w,None)
                note(段=k,种子=F.seed,步骤=st,秒=sec,最低可用物理GB=round(mem.LOW[0],1),最低可提交GB=round(mem.LOW[1],1),显存峰值MB=gm,档位=t['名']); print(f'  {k} {dict(E="编码",S="采样",D="出视频")[st]} {sec:.0f} 秒',flush=True)
        F.L.unlink(missing_ok=True)      # 每段约几十 MB, 视频出好就不需要了
    finally: mem.release()
def queue_file(): return here()/'录制队列.json'
def here(name=None): return WORK/(name or NAME)
RUN=WORK/'录制中.json'      # 父进程登记: 整个录制期间都在, 段与段之间也算
def running():
    try: d=jload(RUN); return d if mem.alive(d['pid']) else None
    except (OSError,ValueError,KeyError): return None
def prog(name=None,**k):
    """工作区/角色/录制进度.json: 开始 总数 完成[[段,种子,秒]] 现在[段,种子,开始] 结果(在录/录完/暂停/出错) 出错"""
    f=here(name)/'录制进度.json'
    try: d=jload(f)
    except (OSError,ValueError): d={}
    if k: d.update(k); jsave(f,d,None)
    return d
def plan(jobs,again=False):
    """查种子、补任务文件 -> 真正要录的 [[段号,种子]]"""
    c=ctx(); jobs=[(c.seg(a)[:2],s) for a,s in jobs]; todo=[]
    for no,s in jobs:
        F=Files(no+' ',s)
        if F.M.is_file() or (not again and c.asset('录像',f'{no}_s{s}.mp4')): print(f'  {no} 种子 {s} 已有录像，跳过'); continue
        # 拆段改名以后旧任务仍在；录新段要有同名的时间表和提示词。
        k=c.seg(no)
        if not all((c.OUT/'任务'/f'{k}.{ext}').is_file() for ext in ('json','txt')): import control; control.make(k)
        u=seeds(no)
        if len(u|{str(s)})>MAXSEED: raise 人话(f'段 {no} 已经用过 {len(u)} 个种子（{"、".join(sorted(u))}），上限 {MAXSEED} 个。不要继续抽，换做法：改描述、改分段，或手工修补。')
        todo.append([no,str(s)])
    return todo
def busy():
    d=running()
    if d: raise 人话(f'已经在录制 {d["角色"]}，这次没有启动，原来的录制不受影响。等它录完，或先运行：新工艺.cmd 暂停')
def main(jobs,again=False):
    """前台录, 录完才返回"""
    busy(); return go(plan(jobs,again))
def go(todo,more=False):
    """父进程. more: 接着上次停下的那一批数段数"""
    busy(); jsave(RUN,dict(pid=os.getpid(),角色=NAME)); awake(1); o=prog(); done=o.get('完成',[]) if more else []; prog(开始=o.get('开始') if more and o.get('开始') else time.time(),总数=len(done)+len(todo),完成=done,现在=None,结果='在录',出错='')
    try: return _main(todo)
    except KeyboardInterrupt: prog(结果='中断',出错='被手动停下'); raise
    except BaseException as e: prog(结果='出错',出错=getattr(e,'why','') or str(e).lstrip('✗ ')); raise
    finally: awake(0); RUN.unlink(missing_ok=True); STATE.unlink(missing_ok=True); FLAG.unlink(missing_ok=True)
def awake(on):
    """录制期间不让电脑自己睡着(屏幕照常可以关)"""
    import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)
def _main(todo):
    n=len(todo); FLAG.unlink(missing_ok=True); print(f'要录 {n} 段'+(f'，大约 {mins(n*pace())}' if n else ''),flush=True); q=queue_file(); idle=0
    if n: backend.pick_port()
    while todo:
        jsave(q,todo)
        if FLAG.exists(): return rest(todo)
        no,s=todo[0]; t=time.time(); prog(现在=[no,s,t]); k=0
        while True:
            WHY().unlink(missing_ok=True); c=subprocess.run([sys.executable,'-X','utf8','-u',__file__,'_跑',no,s],env=dict(os.environ,XGY_ROLE=NAME),stdout=SINK,stderr=SINK,creationflags=backend.NOWIN if SINK else 0).returncode
            if c==0: break
            why=WHY().read_text('utf-8') if WHY().is_file() else '录到一半可用内存太低，已停下保护电脑。关掉一些程序（浏览器、游戏、直播软件）再录。' if c==3 else ''
            if c in(3,4) and SINK and idle<30:                 # 后台录: 显卡或内存被别的程序占着, 等它让出来. 录到一半才不够的少试几次
                idle+=1 if c==4 else 4; prog(出错=why); print(f'  段 {no} 先等一分钟再试：{why}',flush=True); [time.sleep(1) for _ in range(60) if not FLAG.exists()]
                if FLAG.exists(): return rest(todo)
                continue
            if c in(1,4) or k==3: e=人话(f'段 {no} 没录成，已停在这里。{why}\n处理好后运行：新工艺.cmd 继续 {NAME}'); e.why=f'段 {no} 没录成。{why}'; raise e
            k+=1; print(f'  段 {no} 中途退出（{"看门狗" if c==3 else c}），30 秒后从断点续，第 {k}/3 次',flush=True); time.sleep(30)
        idle=0; todo.pop(0); prog(完成=prog()['完成']+[[no,s,round(time.time()-t)]],现在=None,出错='')
    q.unlink(missing_ok=True); prog(结果='录完'); print('录完了。下一步：新工艺.cmd 落格 '+NAME+'（录好还没落的都会落）'); return 0
def rest(todo): FLAG.unlink(missing_ok=True); prog(结果='暂停',现在=None); print(f'已暂停，还剩 {len(todo)} 段。继续用：新工艺.cmd 继续 {NAME}'); return 0
def WHY(): return here()/'录制出错.txt'
def queued(name=None):
    try: return [tuple(x) for x in jload(here(name)/'录制队列.json')]
    except (OSError,ValueError): return []
def resume(back=False):
    q=queued()
    if not q: print(f'{NAME} 没有排着的录制。'); return 0
    busy(); todo=plan(q,True)      # 排着的都是确认要录的
    if not todo: queue_file().unlink(missing_ok=True); prog(结果='录完',现在=None); print('排着的都已经录完。下一步：新工艺.cmd 落格 '+NAME+'（录好还没落的都会落）'); return 0
    return start(todo,True) if back else go(todo,True)
# ---------- 后台录 ----------
def background(jobs,again=False):
    """马上返回, 后台接着录"""
    busy(); todo=plan(jobs,again)
    if not todo: print('没有要录的段。'); return 0
    return start(todo,False)
def start(todo,more):
    jsave(queue_file(),todo)
    if not more: prog(完成=[],总数=len(todo),开始=time.time())
    prog(结果='启动中',出错='',现在=None); far=spawn(); t=time.time()
    while time.time()-t<40 and prog().get('结果')=='启动中': time.sleep(.5)
    d=prog()
    if d['结果']!='在录' and d['结果']!='录完': raise 人话(f'后台录制没有启动起来。{d.get("出错") or "详细记录："+rel(here()/"录制.log")}')
    print(f'已在后台开始录：{len(todo)} 段，大约 {mins(len(todo)*pace())}。'+('关掉这个窗口和对话都不影响，电脑别关机。' if far else '请不要关掉这个窗口，关掉录制可能会停；停了就运行 继续，会从断点接着录。')+f'\n看进度：新工艺.cmd 进度 {NAME}    要用显卡（玩游戏、直播）：新工艺.cmd 暂停'); return 0
def spawn():
    """起一个和当前窗口、当前对话都无关的进程. 能脱离当前作业就直接脱离; 不让脱离就请系统的 WMI 代起; 都不行才留在当前窗口下(返回 False)"""
    f=here()/'后台启动.json'; jsave(f,{k:v for k,v in os.environ.items() if (k.startswith('XGY_') and k!='XGY_PORT') or k=='PYTHONDONTWRITEBYTECODE'}|{'XGY_ROLE':NAME}); a=[sys.executable,'-X','utf8','-u',str(Path(__file__).resolve()),'_后台',str(f)]; no=subprocess.DEVNULL; w=backend.NOWIN|0x200      # 0x200 = 新进程组, 不吃当前窗口的 Ctrl+C
    pop=lambda x:subprocess.Popen(a,stdin=no,stdout=no,stderr=no,creationflags=w|x,cwd=str(HOME))
    try: pop(0x01000000); return True      # CREATE_BREAKAWAY_FROM_JOB
    except OSError: pass
    ps="$s=New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; $r=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$env:XGY_CMD;CurrentDirectory=$env:XGY_DIR;ProcessStartupInformation=$s}; exit [int]$r.ReturnValue"
    try:
        if subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',ps],env=dict(os.environ,XGY_CMD=subprocess.list2cmdline(a),XGY_DIR=str(HOME)),stdin=no,capture_output=True,timeout=60,creationflags=backend.NOWIN).returncode==0: return True
    except (OSError,subprocess.TimeoutExpired): pass
    pop(0); return False
def away():
    """后台进程的入口"""
    global SINK
    SINK=open(here()/'录制.log','a',encoding='utf-8',buffering=1); globals().get('改口',lambda s:0)(SINK); sys.stdout=sys.stderr=SINK; print(time.strftime('\n== %Y-%m-%d %H:%M:%S 后台录制'))
    try: return go(plan(queued(),True),True)
    except BaseException as e: prog(结果='出错',出错=getattr(e,'why','') or str(e).lstrip('✗ ')); print(e); return 1
# ---------- 进度 ----------
def pace(name=None):
    """每段平均几秒: 先看这一批录完的, 再看以前的记录, 都没有就按 3 分钟"""
    t=[x[2] for x in prog(name).get('完成',[]) if x[2]>40][-8:]
    if t: return sum(t)/len(t)
    S={}
    for f in [here(name)/'录制记录.jsonl',*sorted(WORK.glob('*/录制记录.jsonl'),key=lambda x:-x.stat().st_mtime)[:3]]:
        for l in f.read_text('utf-8').splitlines() if f.is_file() else []:
            try: d=json.loads(l); S.setdefault((str(f),d['段'],d['种子']),{})[d['步骤']]=d['秒']
            except (ValueError,KeyError): pass
        v=[sum(x.values())+50 for x in S.values() if len(x)==3][-8:]      # 三步之外, 起停后端约 50 秒
        if v: return sum(v)/len(v)
    return 180
def mins(s): s=max(0,s); return f'{max(1,round(s/60))} 分钟' if s<5400 else f'{s/3600:.1f} 小时'
def status(name=None,show=True):
    """给 进度 命令和工作台用. 返回 dict(在录,角色,第几段,共几段,段,步骤,还要几秒,结果,出错,剩余段); show=False 只要数据"""
    r=running(); name=name or (r or {}).get('角色') or max((f.parent.name for f in WORK.glob('*/录制进度.json')),key=lambda n:(WORK/n/'录制进度.json').stat().st_mtime,default=None)
    if not name:
        if show: print('没有在录制，也没有录过。')
        return dict(在录=False,角色=None)
    d=prog(name); on=bool(r and r['角色']==name); done=d.get('完成',[]); n=d.get('总数',0); now=d.get('现在'); left=queued(name); res=d.get('结果') or '没录过'
    if not on and res in('在录','启动中'): res='中断'
    if res=='排队': import 排队录; w=排队录.line(); res='排队' if name in w else '中断'      # 等的进程没了就不算在排
    try: s=jload(STATE) if on else {}
    except (OSError,ValueError): s={}
    eta=max(0,pace(name)*(n-len(done))-(min(time.time()-now[2],pace(name)*.9) if now else 0)) if on else pace(name)*len(left); o=dict(在录=on,角色=name,第几段=len(done)+1 if on else len(done),共几段=n,段=(s.get('段') or (now[0] if now else None)) if on else None,步骤=s.get('步骤') if on else None,还要几秒=round(eta),结果=res,出错=d.get('出错',''),剩余段=[x[0] for x in left],要求暂停=on and FLAG.exists())
    if show:
        if on: print(f'正在录 {name}：第 {o["第几段"]} 段，共 {n} 段'+(f'（{o["段"]}{"，"+o["步骤"] if o["步骤"] else ""}）' if o['段'] else '')+f'，大约还要 {mins(eta)}'+('；已要求暂停，录完这段就停' if o['要求暂停'] else '')+(f'\n  正在等：{o["出错"]}' if o['出错'] else ''))
        elif res=='排队': print(f'{name} 在排队：{len(left)} 段（大约 {mins(eta)}），前面还有 {"、".join(dict.fromkeys([*([r["角色"]] if r else []),*w[:w.index(name)]])) or "别的重活"}，轮到了自动开始')
        elif left: print(f'{name} 没有在录：录完 {len(done)} 段，还剩 {len(left)} 段（大约 {mins(eta)}），'+{'暂停':'是你要求暂停的','出错':'因为出错停下','中断':'中途被关掉了'}.get(res,res)+(f'\n  原因：{o["出错"]}' if res=='出错' and o['出错'] else '')+f'\n  接着录：新工艺.cmd 继续 {name}')
        elif res=='录完': print(f'{name} 这一批 {n} 段都录完了。')
    return o
if __name__=='__main__':
    if sys.argv[1]=='_后台': sys.exit(away())
    if sys.argv[1]=='_跑':
        try: one(sys.argv[2],sys.argv[3])
        except BaseException as e:
            t=str(e).lstrip('✗ ') or type(e).__name__; WHY().parent.mkdir(parents=True,exist_ok=True); WHY().write_text(t,'utf-8')
            if isinstance(e,人话) and any(x in t for x in BUSY): print(e,file=sys.stderr); sys.exit(4)
            raise
