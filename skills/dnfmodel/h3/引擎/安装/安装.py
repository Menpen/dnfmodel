"""装新工艺要用的东西: 独立的 Python、ComfyUI、PyTorch 等依赖、MiniMax H3 模型. 全部装进数据文件夹, 不碰电脑上已有的 Python 和 ComfyUI. 只用标准库.
顺序: Python 和画图用的小件(装好就能画定妆图) -> ComfyUI -> PyTorch 等依赖 -> 模型. 每样有几个来源, 大文件先测速挑快的; 断了接着下, 换来源也接得上; 最后一律核对 SHA256.
安装                     演练: 下多少、占多少、放哪、多久、许可要点. 不联网不写盘
安装 --同意 [--后台]     开始装. 许可要玩家本人同意. --后台 命令马上返回
安装 --进度 [--json]     装到哪了      安装 --停下  停掉后台的安装, 已下的留着
--不下模型  --仍要安装(显卡不够也装)  --清理缓存"""
import sys,os; from pathlib import Path
if sys.argv[1:2]==['_后台']: import json; _f=Path(sys.argv[2]); os.environ.update(json.loads(_f.read_text('utf-8'))); _f.unlink()      # 见 detach.py. 要抢在 paths 之前
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from paths import *
import base64,collections,hashlib,re,shutil,subprocess,tarfile,threading,time,urllib.request,urllib.error,zipfile
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from urllib.parse import quote
HERE=Path(__file__).resolve().parent; SRC=jload(HERE/'来源.json'); PK=jload(HERE/'依赖清单.json'); LOCK=HERE/'依赖锁定.txt'; STATE=WORK/'安装进度.json'; LOG=WORK/'安装记录.log'; YES=WORK/'许可确认.json'; NOWIN=0x08000000
BIG,TEST,WINDOW,REST,PATIENCE=20_000_000,4,60,5,300      # 多大的文件值得测速; 每个来源测几秒; 慢了多久算慢; 出错后歇几秒; 一个字节都没下到多久就放弃
GO='新工艺.cmd 安装 --同意 --后台'
def dirs(): r=envdir(); return r,r/'ComfyUI',r/'python',r/'_下载'
def gb(n): return f'{n/1e9:.2f}GB'
def sha(f,say=None):
    h=hashlib.sha256(); n=0; t=time.time()
    with open(f,'rb') as q:
        while b:=q.read(1<<23):
            h.update(b); n+=len(b)
            if say and time.time()-t>10: print(f'    {say} {n/f.stat().st_size:.0%}',flush=True); t=time.time()
    return h.hexdigest()
def swap(a,b):
    """改名. 杀毒软件正在扫的文件一时改不动, 多等一会"""
    for i in range(30):
        try: return os.replace(a,b)
        except PermissionError:
            if i==29: raise
            time.sleep(1)
def aside(d):
    """把自己以前装的挪开. 上一次挪开的删掉"""
    o=d.with_name(d.name+'.旧')
    if o.exists(): shutil.rmtree(o,ignore_errors=True)
    if d.exists(): swap(d,o)
# ---------- 装到哪了 ----------
S=dict(状态='在装',步骤='',第几步=0,共几步=0,文件='',来源='',已下=0,总共=0,能定妆=False,提醒='',错误=''); WIN=collections.deque(maxlen=30)
def count(n):
    S['已下']+=n; k=int(time.time())
    if WIN and WIN[-1][0]==k: WIN[-1][1]+=n
    else: WIN.append([k,n])
def speed():
    """最近 20 秒平均 字节/秒"""
    k=time.time(); q=[x for x in list(WIN) if x[0]>k-20]; return max(0,sum(x[1] for x in q))/max(1,k-q[0][0]) if q else 0
def save(): v=speed(); jsave(STATE,dict(S,pid=os.getpid(),开始=T0,更新=time.time(),速度=round(v),还要秒=round((S['总共']-S['已下'])/v) if v>1000 else None))
def beat(every):
    """每 2 秒记一次, 隔一阵打印一行"""
    t=time.time()
    while S['状态']=='在装':
        try: save()
        except OSError: pass
        if time.time()-t>every and S['文件']: t=time.time(); print('  '+bar(jload(STATE)),flush=True)
        time.sleep(2)
def mins(s): return '不到 1 分钟' if s<60 else f'约 {s/60:.0f} 分钟' if s<5400 else f'约 {s/3600:.1f} 小时'
def bar(d): return f'已下 {gb(d["已下"])}，共 {gb(d["总共"])}（{min(1,d["已下"]/max(1,d["总共"])):.0%}）'+(f'，{d["速度"]/1e6:.1f} MB/s，还要{mins(d["还要秒"])}，来自 {d["来源"]}' if d['还要秒'] and d['来源'] else f'，{d["文件"]}' if d['文件'] else '')
def state():
    """安装进度.json, 加上 真的=running/done/error/stopped/broken(中途被关掉)/none"""
    import mem
    try: d=jload(STATE)
    except (OSError,ValueError): return dict(真的='none')
    on=d['状态']=='在装' and time.time()-d['更新']<90 and mem.alive(d['pid']); d['真的']='running' if on else {'装好':'done','出错':'error','停下':'stopped'}.get(d['状态'],'broken'); return d
def told(d):
    k=d['真的']; again=f'已下的都留着，再运行一次会接着下：{GO}'
    if k=='none': return '还没有开始装。看要下多少：新工艺.cmd 安装'
    if k=='done': return '都装好了。'+d['提醒']
    s=f'第 {d["第几步"]} 步，共 {d["共几步"]} 步（{d["步骤"]}）。{bar(d)}。'+('定妆图已经可以画了。' if d['能定妆'] else '')+d['提醒']
    return dict(running='正在装：'+s,error=f'安装停下了：{d["错误"]}\n'+again,stopped='安装已停下。'+again,broken='装到一半断了（电脑重启过，或者窗口被关掉）。'+again)[k]
def brief(d):
    """给 Skill 看的"""
    k=d['真的']; o=dict(status=k,text=told(d))
    return o if k=='none' else dict(o,step=d['第几步'],steps=d['共几步'],step_name=d['步骤'],done_bytes=d['已下'],total_bytes=d['总共'],speed_mb_s=round(d['速度']/1e6,1) if k=='running' else 0,eta_seconds=d['还要秒'] if k=='running' else None,source=d['来源'],sheet_ready=d['能定妆'],error=d['错误'] or None)
# ---------- 下载 ----------
class 不合用(Exception): """这个来源没有要的文件, 或给的是别的东西"""
class 太慢(Exception): pass
class 组:
    """一组能互相代替的来源, 记着各自的速度(字节/秒)"""
    def __init__(s,L): s.L=list(L); s.v={}; s.测过=len(s.L)<2
    def 排(s): return sorted(s.L,key=lambda u:-s.v.get(u,1))      # 没测过的保持原来的先后
_G={}
def group(k): return _G.setdefault(k,组(SRC[k]['来源']))
OPEN=[None]
def web(u,head={},timeout=30):
    """打开网址. 先按电脑的代理设置走; 代理连不上(代理软件没开)就改为直连"""
    q=urllib.request.Request(quote(u,safe="%/:=&?~#+!$,;'@()*[]"),headers={'User-Agent':'dnfmodel-installer','Accept-Encoding':'identity',**head}); o=OPEN[0] or urllib.request.build_opener()
    try: return o.open(q,timeout=timeout)
    except urllib.error.HTTPError: raise
    except OSError as e:
        if OPEN[0] or getattr(getattr(e,'reason',e),'winerror',0)!=10061 or not urllib.request.getproxies(): raise
        print('  电脑设置了代理，但连不上它，改为直连',flush=True); OPEN[0]=urllib.request.build_opener(urllib.request.ProxyHandler({})); return OPEN[0].open(q,timeout=timeout)
def host(u): return u.split('//')[-1].split('/')[0]
def why(e):
    x=getattr(e,'reason',e); w=getattr(x,'winerror',0) or 0
    if w==112 or getattr(x,'errno',0)==28: raise 人话('硬盘满了。清出空间后再运行一次，会接着下。')
    if w==10013: raise 人话('这条命令被禁止联网，多半是 Agent 的沙箱拦住了。让玩家允许它联网（在沙箱外运行），再运行一次，会接着下。')
    return f'HTTP {e.code}' if isinstance(e,urllib.error.HTTPError) else '没有响应' if isinstance(x,TimeoutError) else str(x)[:80]
def got(f): return f.stat().st_size if f.is_file() else 0
def pull(u,path,part,size,limit=0,least=0):
    """从 u 接着 part 往下下. limit: 只下几秒(测速); least: 连着 WINDOW 秒低于这个速度就放手. 返回 字节/秒"""
    have=got(part)
    try: r=web(u+quote(path),{'Range':f'bytes={have}-'},8 if limit else 30)
    except urllib.error.HTTPError as e:
        if e.code in(400,401,403,404,410,416,451): raise 不合用(f'HTTP {e.code}')
        raise
    with r:
        t=(r.headers.get('Content-Range') or '').rsplit('/',1)[-1] if r.status==206 else r.headers.get('Content-Length') or ''
        if have and r.status!=206: raise 不合用('不能接着下')
        if t!=str(size): raise 不合用('给的不是要的文件')      # 多半是登录页或出错页, 一个字节都不写进去
        n=m=0; t0=t1=time.time()
        with open(part,'ab',buffering=1<<20) as f:
            while b:=r.read1(1<<18):
                f.write(b); n+=len(b); count(len(b)); t=time.time()
                if limit and t-t0>limit: return n/(t-t0)
                if least and t-t1>WINDOW:
                    if (n-m)/(t-t1)<least: raise 太慢((n-m)/(t-t1))
                    t1,m=t,n
        if have+n<size: raise ConnectionError('中途断开')
        return n/max(.05,time.time()-t0)
def race(g,path,part,size):
    """每个来源各下几秒, 记下速度. 下到的内容留着接着用"""
    g.测过=True
    for u in g.L:
        if got(part)>=size: return
        S.update(文件='测速',来源=host(u))
        try: g.v[u]=pull(u,path,part,size,limit=TEST)
        except 不合用: g.v[u]=0
        except (OSError,HTTPException) as e: why(e); g.v[u]=0
    print('  测速：'+'，'.join(f'{host(u)} {g.v[u]/1e6:.1f} MB/s' if g.v[u] else f'{host(u)} 连不上' for u in g.排()),flush=True)
def fetch(g,path,to,size,want):
    """把 path 下到 to. 半截存成 .part"""
    to=Path(to); part=to.with_name(to.name+'.part'); to.parent.mkdir(parents=True,exist_ok=True); S.update(文件=to.name,来源='')
    if to.is_file():
        if to.stat().st_size==size and sha(to,'核对 '+to.name[:24])==want: return to
        swap(to,to.with_name(to.name+'.坏')); print(f'  {to.name} 内容不对，改名成 .坏，重新下载')
    if size-got(part)>=BIG and not g.测过: race(g,path,part,size)
    dead,rest,bad,ok,u={},{},0,time.time(),None
    while True:
        have=got(part)
        if have>=size:
            S.update(文件='核对 '+to.name,来源='')
            if have==size and sha(part,'核对 '+to.name[:24])==want: swap(part,to); return to
            part.unlink(); count(-have); bad+=1; g.v[u]=0; print(f'  {to.name} 下完核对不上，删掉重下',flush=True)
            if bad>2: raise 人话(f'{to.name} 下了三次内容都不对，已删掉。换个网络再试。')
            continue
        L=[x for x in g.排() if x not in dead]
        if not L: raise 人话(f'{to.name} 下不到：'+'，'.join(f'{host(x)} {w}' for x,w in dead.items())+'。过一阵再试；一直不行就到 dnfmodel 的 GitHub 页面反馈。')
        u=next((x for x in L if rest.get(x,(0,))[0]<=time.time()),None)
        if u:
            S.update(文件=to.name,来源=host(u)); v=[g.v.get(x,0) for x in L if x!=u]
            try: s=pull(u,path,part,size,least=max(v,default=0)/2); g.v[u]=s if got(part)-have>8e6 else g.v.get(u,s)
            except 太慢 as e: g.v[u]=e.args[0]; print(f'  {host(u)} 变慢了，换一个来源接着下',flush=True)
            except 不合用 as e: dead[u]=str(e)
            except (OSError,HTTPException) as e: w=why(e); k=0 if got(part)>have else rest.get(u,(0,0))[1]; rest[u]=(time.time()+min(60,REST*2**k),k+1); print(f'  {host(u)} 断了（{w}），'+('换一个来源接着下' if len(L)>1 else '歇一下接着下'),flush=True)
            if got(part)>have: ok=time.time()
        else: time.sleep(.5)
        if time.time()-ok>PATIENCE: raise 人话('网络断了，几个来源都连不上。已下的都留着，网好了再运行一次会接着下。')
# ---------- 要装什么 ----------
def lockid(): return sha(LOCK)
def marked(n): f=envdir()/n; return f.is_file() and f.read_text('utf-8').strip()==lockid()
def comfy_ok(c):
    try: return SRC['ComfyUI']['版本'] in (Path(c)/'comfyui_version.py').read_text('utf-8')
    except OSError: return False
def libs_ok(): return bool(comfy_python(False)) and (bool(val('ComfyUI')) or marked('依赖装好.txt'))
def sheet_ok(): return libs_ok() or bool(comfy_python(False)) and marked('先装好.txt')      # 能不能画定妆图
def model_plan():
    """[(文件信息, 目标, 状态)] 状态: 齐 / 大小不对 / 缺"""
    m=models(); o=[]
    for f in SRC['模型']['文件']: q=m/f['位置']; o.append((f,q,'缺' if not q.is_file() else '齐' if q.stat().st_size==f['字节'] else '大小不对'))
    return o
def packs(first): return [x for x in PK if bool(x.get('先装'))==first]
def left(f,n): return 0 if got(f)==n else n-min(n,got(f.with_name(f.name+'.part')))
def room(d):
    """d 所在的盘 (盘, 剩多少字节)"""
    import mem; m=mem._sim() or {}
    while not d.exists() and d!=d.parent: d=d.parent
    try: return d.anchor,int(m['硬盘']*1e9) if '硬盘' in m else shutil.disk_usage(d).free
    except OSError: return d.anchor,0
def plan(no_model=False):
    """dict(项=[dict(步,名,总,缺,占,齐)], 下载, 占用, 盘=[(盘,要,剩)], 差=[说明]). 要: 装的过程里最多用到多少, 不含余量"""
    r,c,y,dl=dirs(); W=dl/'wheels'; P,U=SRC['Python'],SRC['依赖占用']; o=[]; add=lambda 步,名,总,缺,占,齐:o.append(dict(步=步,名=名,总=总,缺=0 if 齐 else 缺,占=占,齐=齐))
    if not val('ComfyUI'):
        n=lambda first:sum(x['字节'] for x in packs(first)); m=lambda first:sum(left(W/x['文件'],x['字节']) for x in packs(first)); s=sheet_ok()
        add('python','Python 和画图用的小件',P['字节']+n(True),(0 if (y/'python.exe').is_file() else left(dl/P['文件'],P['字节']))+m(True),P['占用']+U['画图用的小件'],s)
        add('comfy',f'ComfyUI {SRC["ComfyUI"]["版本"]}',SRC['ComfyUI']['字节'],SRC['ComfyUI']['字节'],SRC['ComfyUI']['占用'],comfy_ok(c)); add('libs','PyTorch 等依赖',n(False),m(False),U['其余'],libs_ok())
    if not no_model: L=model_plan(); add('models',f'{SRC["模型"]["名字"]} 模型 {len(L)} 个',sum(f['字节'] for f,_,_ in L),sum(0 if k=='齐' else left(q,f['字节']) for f,q,k in L),sum(f['字节'] for f,_,_ in L),all(k=='齐' for _,_,k in L))
    a=[x for x in o if not x['齐']]; b=[x for x in a if x['步']!='models']; big=sum(x['缺'] for x in a if x['步']=='models'); soft=sum(x['占'] for x in b); tmp=sum(x['缺'] for x in b); d1,f1=room(r); d2,f2=room(models())
    disk=[(d1,max(soft+tmp,soft+big),f1)] if d1==d2 else [(d1,soft+tmp,f1),(d2,big,f2)]
    return dict(项=o,下载=sum(x['缺'] for x in o),占用=sum(x['占'] for x in o),盘=disk,差=[(d,n+5e9,f) for d,n,f in disk if n and f<n+5e9])
def disk(d): return d[0]+' 盘' if d[1:2]==':' else d
def lacking(q): return '；'.join(f'{disk(d)}只剩 {f/1e9:.0f}GB，装新工艺要 {n/1e9:.0f}GB' for d,n,f in q['差'])
def consented():
    """玩家以前同意过现在这份许可"""
    try: return jload(YES)['许可']==SRC['模型']['许可']
    except (OSError,ValueError,KeyError): return False
def wait(n,m): return max(1,round(n*8/m/1e6/60))
def rehearse(no=False,anyway=False):
    """一屏说清. 不联网不写盘"""
    q=plan(no); n=q['下载']
    if not n and all(x['齐'] for x in q['项']): print('要用的都装好了，不用下载。'); return 0
    import mem; v,t=mem.verdict(); print(t)
    if v=='不够' and not anyway: print('不用下载任何东西。'); return 0
    print(f'\n还要下载约 {n/1e9:.1f}GB，装好一共占约 {q["占用"]/1e9:.0f}GB，请留出 {max(1,(sum(x[1] for x in q["盘"])+5e9)/5e9).__ceil__()*5}GB。100M 宽带约 {wait(n,100)} 分钟，300M 约 {wait(n,300)} 分钟；断了会接着下。')
    print(f'放在 {HOME}（'+'，'.join(f'{disk(d)}剩 {f/1e9:.0f}GB' for d,_,f in q['盘'])+'）。'+(f'运行环境放在 {envdir()}。' if not envdir().is_relative_to(HOME) else '')+'只装进这里，不碰电脑上已有的 Python 和 ComfyUI。')
    for i,x in enumerate(q['项'],1): print(f'  {i}. {x["名"]}：'+('有了' if x['齐'] else f'{gb(x["缺"])}'+('（已下了一部分，接着下）' if x['缺']<x['总'] else '')+('。装好这一步就能开始画定妆图，不用等后面的' if x['步']=='python' else '')))
    if q['差']: print('空间不够：'+lacking(q)+'。清出空间，或换到别的盘：dnfmodel craft --set 新的文件夹')
    print('\n'+(HERE/'许可提示.txt').read_text('utf-8')); print(f'这是演练，什么都没下载。把下载量、位置、时间和许可要点讲给玩家听。玩家本人明确说同意以后，才运行：{GO}\n玩家没有亲口同意，或者说“你决定”，都不算同意。'); return 0
# ---------- 一步一步装 ----------
def run(a,what,**k):
    r=subprocess.run([str(x) for x in a],stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',errors='replace',creationflags=NOWIN,**k)
    if r.returncode: f=LOG.with_name('安装出错.txt'); f.write_text(r.stdout+'\n'+r.stderr,'utf-8'); raise 人话(f'{what}没有成功（详细记录：{rel(f)}）。再运行一次会接着做；还不行就把最后几行发到 dnfmodel 的 GitHub 页面。')
    return r.stdout
def wheels(first):
    d=dirs()[3]/'wheels'
    for x in packs(first): fetch(group(x.get('组','PyPI')),x.get('路径') or x['文件'],d/x['文件'],x['字节'],x['SHA256'])
def pip(first,mark):
    """用装好的 Python 自带的 pip, 只从下好的文件装, 不联网; 锁定文件里的哈希由 pip 再核对一遍"""
    r,_,y,dl=dirs(); names={x['名'] for x in packs(first)}; keep=False; o=[]; S.update(文件='正在安装',来源='')
    for l in LOCK.read_text('utf-8').splitlines():
        m=re.match(r'([\w.\-]+)==',l); keep=m[1] in names if m else keep and l[:1].isspace()
        if keep: o.append(l)
    q=dl/'这次装.txt'; q.write_text('\n'.join(o)+'\n','utf-8')
    run([y/'python.exe','-I','-X','utf8','-m','pip','--isolated','--disable-pip-version-check','--no-input','install','--no-index','--find-links',dl/'wheels','--no-deps','--require-hashes','--only-binary=:all:','--ignore-installed','--no-cache-dir','--no-warn-script-location','-r',q],'安装依赖'); (r/mark).write_text(lockid(),'utf-8')
def step_python():
    """独立的 Python 加画定妆图要的几个包"""
    r,_,y,dl=dirs(); P=SRC['Python']
    if not (y/'python.exe').is_file() or (r/'先装好.txt').is_file() and not marked('先装好.txt'):      # 没装过, 或是上一版锁定的那套
        f=fetch(组(P['来源']),P['文件'],dl/P['文件'],P['字节'],P['SHA256']); t=dl/'python解压'; shutil.rmtree(t,ignore_errors=True); S['文件']='解压 Python'
        with tarfile.open(f) as z: z.extractall(t,**({'filter':'data'} if hasattr(tarfile,'data_filter') else {}))
        aside(y); [(r/n).unlink(missing_ok=True) for n in('先装好.txt','依赖装好.txt')]; swap(t/'python',y)
    wheels(True); pip(True,'先装好.txt'); S['能定妆']=True; save(); print('  定妆图已经可以画了，后面的边画边装。',flush=True)
def listing(d):
    """解压后的文件清单指纹, 算法写在 来源.json"""
    L=sorted((f.relative_to(d).as_posix(),f) for f in d.rglob('*') if f.is_file()); return len(L),hashlib.sha256(''.join(f'{sha(f)}  {n}\n' for n,f in L).encode()).hexdigest()
def step_comfy():
    r,c,y,dl=dirs(); K=SRC['ComfyUI']; t=dl/'comfy解压'; good=(K['文件数'],K['清单SHA256']); q=None; n0=S['已下']
    for u in(x.format(**K) for x in K['压缩包']):
        shutil.rmtree(t,ignore_errors=True); z=dl/'comfyui.zip'; z.parent.mkdir(parents=True,exist_ok=True); S.update(文件='ComfyUI',来源=host(u))
        try:
            with web(u) as w,open(z,'wb') as f:
                while b:=w.read(1<<18):
                    f.write(b); count(len(b))
                    if f.tell()>200e6: raise 不合用('给的不是要的文件')
            with zipfile.ZipFile(z) as f:
                if any(n.startswith(('/','\\')) or '..' in Path(n).parts or ':' in n for n in f.namelist()): raise 不合用('压缩包里有不该有的路径')
                f.extractall(t)
            L=list(t.iterdir()); q=L[0] if len(L)==1 and listing(L[0])==good else None
            if q: break
            print(f'  {host(u)} 给的 ComfyUI 核对不上，换一个来源',flush=True)
        except (OSError,HTTPException,不合用,zipfile.BadZipFile) as e: print(f'  {host(u)} 下不到 ComfyUI（{why(e)}），换一个来源',flush=True)
        S['已下']=n0
    if not q: q=one_by_one(t,good)
    S.update(文件='整理 ComfyUI',来源=''); aside(c); swap(q,c); S['已下']=n0+K['字节']; subprocess.run([str(y/'python.exe'),'-I','-m','compileall','-q','-j','2',str(c)],stdin=subprocess.DEVNULL,capture_output=True,creationflags=NOWIN)      # 先编译好, 以后每次启动快几秒
def one_by_one(t,good):
    """压缩包都下不到: 从 jsDelivr 一个文件一个文件地下. 清单本身也要先对上指纹"""
    K=SRC['ComfyUI']; F=[]
    def walk(L,b):
        for x in L: walk(x['files'],b+x['name']+'/') if x['type']=='directory' else F.append((b+x['name'],base64.b64decode(x['hash']).hex()))
    try:
        with web(K['清单'].format(**K)) as r: walk(json.loads(r.read())['files'],'')
    except (OSError,HTTPException,ValueError,KeyError) as e: raise 人话(f'ComfyUI 下不到（{why(e)}）。过一阵再运行一次，会接着做。')
    F.sort()
    if (len(F),hashlib.sha256(''.join(f'{h}  {n}\n' for n,h in F).encode()).hexdigest())!=good: raise 人话('ComfyUI 的文件清单核对不上，没有安装。过一阵再试。')
    shutil.rmtree(t,ignore_errors=True); d=t/'ComfyUI'; S.update(来源=host(K['逐个文件'][0])); print(f'  改为逐个文件下载，共 {len(F)} 个',flush=True)
    def one(x):
        n,h=x; e=''
        for k in range(6):
            u=K['逐个文件'][k%len(K['逐个文件'])].format(**K)
            try:
                with web(u+quote(n)) as r: b=r.read()
                if hashlib.sha256(b).hexdigest()==h: f=d/n; f.parent.mkdir(parents=True,exist_ok=True); f.write_bytes(b); return
                e='内容不对'
            except (OSError,HTTPException) as x_: e=why(x_)
            time.sleep(k)
        raise 人话(f'ComfyUI 的 {n} 下不到（{e}）。过一阵再运行一次。')
    with ThreadPoolExecutor(8) as p: list(p.map(one,F))
    if listing(d)!=good: raise 人话('ComfyUI 下完核对不上，没有安装。过一阵再试。')
    return d
def step_libs():
    r,_,y,dl=dirs(); wheels(False); pip(False,'依赖装好.txt'); shutil.rmtree(dl/'wheels',ignore_errors=True); S['文件']='试一下显卡'; ok,t=try_card()
    if not ok: S['提醒']=t; print('  '+t,flush=True)
def try_card():
    """用录制时的同一套设置问 PyTorch 看到的是哪张卡. (对不对, 说明)"""
    import mem; c=mem.pick(); y=comfy_python(False)
    if not c or not y: return False,'没有能用的显卡或 Python。'
    code='import torch;c=torch.cuda;print("看到",c.is_available() and c.get_device_name(0)+"|"+str(c.device_count()))'
    try: o=subprocess.run([str(y),'-X','utf8','-c',code],env=dict(os.environ,**mem.card_env()),stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180,creationflags=NOWIN).stdout.split('看到 ')[-1].strip()
    except (OSError,subprocess.TimeoutExpired): o=''
    ok=o==f'{c.名}|1'; return ok,f'录制用的就是 {mem.short(c.名)}' if ok else f'PyTorch 还用不了显卡 {mem.short(c.名)}（'+(f'它看到的是 {o}' if o else '它没能启动')+'）。把显卡驱动更新到最新，重启后运行：新工艺.cmd 检查'
def step_models():
    for f,q,_ in model_plan(): fetch(group('模型'),f['位置'],q,f['字节'],f['SHA256'])
def install(no=False,every=15):
    global T0
    q=plan(no); L=[x for x in q['项'] if not x['齐']]; T0=time.time(); S.update(状态='在装',共几步=len(L),总共=sum(x['总'] for x in q['项']),能定妆=sheet_ok()); S['已下']=S['总共']-q['下载']; save(); threading.Thread(target=beat,args=(every,),daemon=True).start(); end='出错',''
    try:
        for i,x in enumerate(L,1): S.update(步骤=x['名'],第几步=i,文件='',来源=''); print(f'[{i}/{len(L)}] {x["名"]}',flush=True); dict(python=step_python,comfy=step_comfy,libs=step_libs,models=step_models)[x['步']]()
        shutil.rmtree(dirs()[3],ignore_errors=True); [shutil.rmtree(d.with_name(d.name+'.旧'),ignore_errors=True) for d in dirs()[1:3]]; end='装好',''; print(f'都装好了，用了{mins(time.time()-T0)}。'+(S['提醒'] or '再核对一遍：新工艺.cmd 检查'),flush=True); return 0
    except KeyboardInterrupt: end='停下',''; raise
    except 人话 as e: end='出错',str(e).lstrip('✗ '); raise
    except OSError as e: end='出错',why(e); raise 人话(f'安装停下了：{end[1]}。再运行一次会接着做。')
    except BaseException as e: end='出错',f'{type(e).__name__}：{e}'; raise
    finally: S.update(状态=end[0],错误=end[1],文件='',来源=''); save()
def background(no):
    import detach; f=detach.pack(WORK/'安装启动.json'); t=time.time(); was=state().get('开始'); far=detach.start([sys.executable,'-X','utf8','-u',Path(__file__).resolve(),'_后台',f,*(['--不下模型'] if no else [])])
    while time.time()-t<40:
        d=state()
        if d['真的']!='none' and d['开始']!=was: break      # 是这一次的记录, 不是上一次留下的
        time.sleep(.3)
    else: raise 人话(f'后台安装没有启动起来（详细记录：{rel(LOG)}）。去掉 --后台 再运行一次。')
    print(told(d) if d['真的'] in('error','done') else '已经在后台开始装，'+('关掉窗口和对话都不影响，电脑别关机。' if far else '请先不要关掉这个窗口。')+'装好第一步（几分钟）就能画定妆图。\n看进度：新工艺.cmd 安装 --进度    先停下：新工艺.cmd 安装 --停下'); return 0
def stop():
    d=state()
    if d['真的']!='running': print('现在没有在装。'+('' if d['真的']=='none' else told(d))); return 0
    subprocess.run(['taskkill','/F','/T','/PID',str(d['pid'])],capture_output=True,creationflags=NOWIN); d.pop('真的'); jsave(STATE,dict(d,状态='停下')); print(told(state())); return 0
def main(a):
    a=list(a); no='--不下模型' in a
    if '--进度' in a: d=state(); print(json.dumps(brief(d),ensure_ascii=False) if '--json' in a else told(d)); return 0
    if '--停下' in a: return stop()
    d=state()
    if d['真的']=='running': print(('已经在装了，不用再开一次。\n' if '--同意' in a else '')+told(d)); return 0
    if '--清理缓存' in a: shutil.rmtree(dirs()[3],ignore_errors=True); print('下到一半的安装文件已删除'); return 0
    if '--同意' not in a: return rehearse(no,'--仍要安装' in a)
    q=plan(no); import mem; v,t=mem.verdict()
    if all(x['齐'] for x in q['项']): print('要用的都装好了，不用下载。'); return 0
    if v=='不够' and '--仍要安装' not in a: raise 人话(t+'没有开始下载。')
    if q['差']: raise 人话(f'空间不够，没有开始：{lacking(q)}。清出空间再试，或换到别的盘：dnfmodel craft --set 新的文件夹')
    if os.environ.get('CODEX_SANDBOX_NETWORK_DISABLED') in('1','true'): raise 人话('没有开始：这条命令在 Codex 的沙箱里，联不了网。请申请在沙箱外运行（让玩家点允许），再运行一次。')
    jsave(YES,dict(时间=time.strftime('%Y-%m-%d %H:%M:%S'),许可=SRC['模型']['许可'],说明='玩家本人看过要点并同意后，带 --同意 运行了安装'))
    return background(no) if '--后台' in a else install(no)
if __name__=='__main__' and sys.argv[1:2]==['_后台']:
    WORK.mkdir(parents=True,exist_ok=True); sys.stdout=sys.stderr=open(LOG,'a',encoding='utf-8',buffering=1); 改口(sys.stdout); print(time.strftime('\n== %Y-%m-%d %H:%M:%S 后台安装'))
    try: install('--不下模型' in sys.argv,60)
    except BaseException as e: print(e); import traceback; traceback.print_exc(); sys.exit(1)
