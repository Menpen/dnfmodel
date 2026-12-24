"""合成: 选用的各段 -> 全套帧. 角色.json 的“选用”决定每段用哪个种子, “修补”按顺序列出可选步骤:
  引擎:沿用           素体相同的帧直接用来源帧(职业库 沿用 表, 位移自动算)
  引擎:碎点<=N        去掉孤立碎点
  引擎:补眼           照定妆图把糊掉的眼睛补回去, 只补有把握的, 其余列出来(见 eyes.py). 引擎:补眼=只看 只出对照图. 放在 引擎:沿用 前面
  引擎:对调=A-B,C-D    走路、跑步整圈录得好, 只是左右腿差半圈: 前后两半整帧对调. 放在最前面
  引擎:共用头=S:A-B     A-B 帧共用 S 帧的头, 脸不再逐帧变. 可写几组, 空格隔开. 放在 引擎:补眼 后面
  引擎:补洞<=N        衣服和灰底太像抠出来的小洞, 原版那里不透明的才补(先试 落格 里的 "灰底同色":1)
  引擎:描边           外圈一格统一用定妆的边色(只适合大色块平涂的定妆, 见 flat.py)
  指令[:组名]         角色目录 修补.json 里写的小修, 不用写程序(见 修补指令.py). 有这个文件又没登记的, 自动排在 引擎:沿用 前面
  修补:函数名          角色目录 修补.py 里的函数, 参数是 P={帧:700 画布}"""
from ctx import *
def landed(no,s):
    import landing; d=landing.done(no,s); return d['p'] if d else landing.one(no,s,quiet=True)
def picks():
    o=[]
    for a in CFG.get('选用',[]):
        no,s,*f=a.split(':'); o.append((no,int(s),{int(x) for x in f[0].split(',')} if f else None))
    if not o: raise 人话(f'{NAME} 还没有选用任何一段。看过审图后运行：新工艺.cmd 选用 {NAME} 01:20261222')
    return o
_al=None
def alias():
    """{帧:(来源,右移,下移,素体差格数)}; 位移没写死的按素体最佳平移算"""
    global _al
    if _al is None:
        _al={}
        for i,(j,dx,dy) in ((int(k),v) for k,v in SEGS['沿用'].items()):
            a,b=B_(j),B_(i); A,D=bb(a[...,3]>0),bb(b[...,3]>0); ys=slice(min(A[1],D[1])-16,max(A[3],D[3])+16); xs=slice(min(A[0],D[0])-16,max(A[2],D[2])+16)
            def f(x,y): q=np.roll(a,(y,x),(0,1)); return int(((q!=b).any(-1)&((q[...,3]>0)|(b[...,3]>0))).sum())
            if dx is None: n,dx,dy=min((f(x,y),x,y) for x in range(D[0]-A[0]-2,D[0]-A[0]+3) for y in range(D[3]-A[3]-2,D[3]-A[3]+3))
            else: n=f(dx,dy)
            _al[i]=(j,dx,dy,n)
    return _al
def step(P,name):
    a,_,b=name.partition(':')
    if a=='引擎' and b=='沿用':
        for i,(j,dx,dy,_) in alias().items():
            if j in P: P[i]=np.roll(P[j],(dy,dx),(0,1))
    elif a=='引擎' and b.startswith('碎点<='):
        import repair; [repair.specks(P.__setitem__(i,F.copy()) or P[i],int(b[4:])) for i,F in list(P.items())]
    elif a=='引擎' and b.startswith('补洞<='): import repair; r=repair.patch_holes(P,int(b[4:])); print('  补洞',sum(r.values()),'格：'+('、'.join(f'{i} 帧 {n}' for i,n in r.items()) or '没有洞'))
    elif a=='引擎' and b[:3] in('对调=','共用头'):
        import repair,修补指令 as Z; q=b.split('=',1)[-1]
        try: G=[[Z.frames(x) for x in g.replace(':',',').split(',')] for g in q.split()]; assert G and all(len(g)==2 for g in G)
        except (ValueError,AssertionError): raise 人话(f'“{name}”写错了。写法："引擎:对调=136-139,140-143" 或 "引擎:共用头=98:99-105"')
        for x,y in G:
            if b[0]=='共': repair.share(P,x[0],y); continue
            if len(x)!=len(y): raise 人话(f'“{name}”两半的帧数要一样多')
            repair.swap_half(P,x,y)
    elif a=='引擎' and b.startswith('补眼'): import eyes; eyes.step(P,b=='补眼=只看')
    elif a=='引擎' and b=='描边': import flat; flat.outline(P)
    elif a=='指令': import 修补指令; 修补指令.run(P,b)
    elif a=='修补':
        import importlib.util as U
        if '修补' not in sys.modules: q=U.spec_from_file_location('修补',RD/'修补.py'); m=U.module_from_spec(q); sys.modules['修补']=m; q.loader.exec_module(m)
        getattr(sys.modules['修补'],b)(P)
    else: raise 人话(f'不认识的修补步骤“{name}”')
def build(partial=False):
    P={}
    for no,s,only in picks(): P.update({i:F for i,F in landed(no,s).items() if only is None or i in only})
    P={i:F.copy() for i,F in P.items()}
    L=list(CFG.get('修补',['引擎:沿用']))
    if (RD/'修补.json').is_file() and not any(n.partition(':')[0]=='指令' for n in L): L.insert(L.index('引擎:沿用') if '引擎:沿用' in L else len(L),'指令')
    for n in L:
        try: step(P,n); print('  步骤',n,'完成',flush=True)
        except KeyError as e:
            if not partial: raise 人话(f'步骤“{n}”需要文件 {e} 帧，但它还没录。录齐，或加 --缺帧也做 先看一部分。')
            print('  步骤',n,'跳过: 缺帧',e)
    return P
def save(P,to=None):
    to=Path(to or OUT/'帧'); to.mkdir(parents=True,exist_ok=True); cols=set(); semi=0; ok=set(map(tuple,pal().astype(np.uint8)))
    for i in sorted(P):
        q=native(P[i])
        if (P[i][...,3]>0).sum()!=(q[...,3]>0).sum(): raise 人话(f'文件 {i} 的人物超出 500×500 画布，检查落格位移。')
        cols|=set(map(tuple,np.unique(q[q[...,3]>0][:,:3],axis=0))); semi+=int(((q[...,3]>0)&(q[...,3]<255)).sum()); t=to/f'{i:04d}.tmp'; Image.fromarray(q).save(t,'PNG'); os.replace(t,to/f'{i:04d}.png')
    miss=[i for i in range(NF) if not (to/f'{i:04d}.png').is_file()]; print(f'写入 {len(P)} 帧，全套还缺 {len(miss)} 帧'+(f'：{miss}' if miss else '')+f'；颜色 {len(cols)}，色板外 {len(cols-ok)}，半透明 {semi}'); return miss
def frames_id(d=None):
    import hashlib; h=hashlib.sha256()
    for f in sorted(Path(d or OUT/'帧').glob('[0-9]*.png')): h.update(f.name.encode()); h.update(rd(f).tobytes())
    return h.hexdigest()[:16]
