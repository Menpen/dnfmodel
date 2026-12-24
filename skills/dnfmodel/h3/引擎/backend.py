"""后台启动/关闭 ComfyUI, 不开浏览器, 不加载别人的插件. 只用标准库"""
from paths import *
import mem,time,subprocess,contextlib,urllib.request,urllib.error
NOW=int(os.environ.get('XGY_PORT') or PORT); NOWIN=0x08000000; BK=WORK/'_后端'; IN,OUTD,LOG=BK/'input',BK/'output',BK/'log'
def request(path,payload=None,timeout=8):
    q=urllib.request.Request(f'http://127.0.0.1:{NOW}{path}',data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q,timeout=timeout) as r: return json.load(r)
def health():
    try: return request('/system_stats')
    except (OSError,ValueError): return None
def port_free(q=None):
    """没人在听, 自己也绑得上(系统保留的端口绑不上)"""
    import socket; q=q or NOW
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex(('127.0.0.1',q))==0: return False
    with socket.socket() as s:
        try: s.bind(('127.0.0.1',q)); return True
        except OSError: return False
def pick_port(wait=12):
    """定下这次用的端口. 上一次关闭可能还没放干净, 先等几秒; 还占着就换一个空的. 占着端口的是别人的程序, 不去动它"""
    global NOW
    t=time.time()
    while not port_free(NOW):
        if time.time()-t<wait: time.sleep(1); continue
        q=next((x for x in range(PORT+1,min(PORT+80,65536)) if x!=NOW and port_free(x)),None)
        if q is None: raise 人话(f'端口 {PORT} 和后面的 80 个都被占用。重启电脑，或在 配置.json 换一个“端口”。')
        print(f'  端口 {NOW} 被别的程序占用，这次改用 {q}，不影响录制',flush=True); NOW=q; break
    os.environ['XGY_PORT']=str(NOW); return NOW      # 之后的子进程直接用这个, 不用每段再等
_job=None
def leash():
    """本进程万一被强行关掉, 系统会顺手关掉它起的后端, 不会留一个占着显卡和端口的空壳. 做不到就算了, 不影响录制"""
    global _job
    if _job: return
    import ctypes as c; k=c.WinDLL('kernel32',use_last_error=True); k.CreateJobObjectW.restype=k.GetCurrentProcess.restype=c.c_void_p
    class B(c.Structure): _fields_=[('a',c.c_int64),('b',c.c_int64),('flags',c.c_uint32),('mi',c.c_size_t),('ma',c.c_size_t),('n',c.c_uint32),('aff',c.c_size_t),('pri',c.c_uint32),('sch',c.c_uint32)]
    class E(c.Structure): _fields_=[('b',B),('io',c.c_uint64*6),('p',c.c_size_t),('j',c.c_size_t),('pp',c.c_size_t),('pj',c.c_size_t)]
    j=c.c_void_p(k.CreateJobObjectW(None,None)); e=E(); e.b.flags=0x2000      # 0x2000 = 句柄关闭时结束里面的进程
    if j and k.SetInformationJobObject(j,9,c.byref(e),c.sizeof(e)) and k.AssignProcessToJobObject(j,c.c_void_p(k.GetCurrentProcess())): _job=j
WANT=[('显存不足',('out of memory','OutOfMemoryError','Allocation on device'),'显存不够。关掉游戏、直播和别的占显卡的程序再试。'),('模型',('not in list','safetensors','HeaderTooLarge','InvalidHeader'),'模型文件缺失或损坏。运行：新工艺.cmd 检查 --校验模型'),('插件',("Node '","does not exist",'missing_node_type'),'ComfyUI 版本太旧，缺 MiniMax H3 节点。需要 v0.42.1，运行：新工艺.cmd 安装'),('依赖',('ModuleNotFoundError','ImportError','No module named'),'ComfyUI 的运行环境不完整。运行：新工艺.cmd 安装'),('磁盘',('No space left','WinError 112'),'硬盘满了，先清理空间。')]
def human(t,d='ComfyUI 出错了'):
    for _,k,m in WANT:
        if any(x in t for x in k): return m
    return d
def yaml():
    """模型目录和自带节点目录, 每次启动现写, 不改 ComfyUI 自己的设置"""
    m=models(); q=lambda x:"'"+Path(x).resolve().as_posix().replace("'","''")+"'"; t=f"dnf_kit_models:\n  base_path: {q(m)}\n"+''.join(f"  {k}: '{k}/'\n" for k in('diffusion_models','text_encoders','vae'))+f"dnf_kit_nodes:\n  base_path: {q(ENG)}\n  custom_nodes: '节点/'\n"
    BK.mkdir(parents=True,exist_ok=True); (BK/'paths.yaml').write_text(t,'utf-8'); return BK/'paths.yaml'
class 被抢(人话): pass
@contextlib.contextmanager
def run(stage,t,pids):
    """起一个后端, 用完关闭. stage: E 编码 / S 采样 / D 解码. 刚看过空着的端口又被别的程序抢走时, 换一个再起"""
    for left in(2,1,0):
        w=_run(stage,t,pids)
        try: b=w.__enter__(); break
        except 被抢 as e:
            if not left: raise 人话(str(e).lstrip('✗ '))
            print('  端口刚被别的程序占走，换一个再启动',flush=True)
    try: yield b
    finally: w.__exit__(None,None,None)
@contextlib.contextmanager
def _run(stage,t,pids):
    q=pick_port(); leash(); c,y=core(),yaml(); card=mem.card_env() if len(mem.gpu())>1 else {}; [d.mkdir(parents=True,exist_ok=True) for d in(IN,OUTD,LOG,BK/'user',BK/'temp')]
    a=[str(comfy_python()),'-u','main.py','--listen','127.0.0.1','--port',str(q),*([] if card else ['--cuda-device','0']),'--offline','--disable-auto-launch','--disable-all-custom-nodes','--whitelist-custom-nodes','h3_stage','--cache-none','--reserve-vram',str(t['保留显存']),'--vram-headroom',str(t['留显存'][stage]),'--disable-pinned-memory','--extra-model-paths-config',str(y),'--input-directory',str(IN),'--output-directory',str(OUTD),'--temp-directory',str(BK/'temp'),'--user-directory',str(BK/'user')]
    lf=LOG/f'{time.strftime("%m%d_%H%M%S")}_{stage}.log'; lg=open(lf,'wb'); b=subprocess.Popen(a,cwd=c,stdout=lg,stderr=lg,stdin=subprocess.DEVNULL,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',**card),creationflags=NOWIN); pids.append(b.pid); b.log=lf
    try:
        t0=time.time()
        while b.poll() is not None or health() is None:      # 先看自己起的还在不在, 免得连到别人的 ComfyUI
            if b.poll() is not None or time.time()-t0>240: lg.flush(); raise (被抢 if b.poll() is not None and not port_free(q) else 人话)(human(lf.read_text('utf-8','ignore'),'ComfyUI 没能启动。')+f'（详细记录：{rel(lf)}）')
            time.sleep(1)
        yield b
    finally:
        pids.remove(b.pid); subprocess.run(['taskkill','/F','/T','/PID',str(b.pid)],capture_output=True,creationflags=NOWIN); lg.close(); time.sleep(3); t0=time.time()
        while time.time()-t0<10 and not port_free(q): time.sleep(.5)      # 等端口放干净, 下一步马上要用
        for f in sorted(LOG.glob('*.log'))[:-30]: f.unlink(missing_ok=True)
def submit(b,g):
    """交一个工作流并等完, 返回 (outputs, 秒, 显存峰值MB)"""
    t=time.time()
    try: pid=request('/prompt',{'prompt':g,'client_id':'dnfkit'},30)['prompt_id']
    except urllib.error.HTTPError as e: x=e.read().decode('utf-8','ignore'); (LOG/'最近的错误.txt').write_text(x,'utf-8'); raise 人话(human(x,'ComfyUI 不接受这个工作流。')+f'（详细记录：{rel(LOG/"最近的错误.txt")}）')
    gm=0; miss=0
    while True:
        try: h=request('/history/'+pid,timeout=60); miss=0
        except (OSError,ValueError):
            miss+=1; h={}
            if b.poll() is not None or miss>20: raise 人话(human(b.log.read_text('utf-8','ignore'),'ComfyUI 中途退出了。')+f'（详细记录：{rel(b.log)}）')
        if pid in h: break
        gm=max([gm]+[int(x[2]*1024) for x in mem.gpu()]); time.sleep(1)
    st=h[pid]['status']
    if st['status_str']!='success': x=json.dumps(st,ensure_ascii=False); (LOG/'最近的错误.txt').write_text(x,'utf-8'); raise 人话(human(x,'这一步没做成。')+f'（详细记录：{rel(LOG/"最近的错误.txt")}）')
    return h[pid]['outputs'],round(time.time()-t,1),gm
@contextlib.contextmanager
def shared_lock():
    """可选: 和本机其他 H3 程序共用一把锁(配置.json 其他程序共用的锁), 免得两边同时占显卡"""
    f=val('其他程序共用的锁')
    if not f or not p(f).parent.is_dir(): yield; return
    import msvcrt
    with p(f).open('a+b') as h:
        if p(f).stat().st_size==0: h.write(b' '); h.flush()
        h.seek(0)
        try: msvcrt.locking(h.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: raise 人话('本机另一个 H3 程序正在用显卡，等它做完再录。')
        try: yield
        finally: h.seek(0); msvcrt.locking(h.fileno(),msvcrt.LK_UNLCK,1)
