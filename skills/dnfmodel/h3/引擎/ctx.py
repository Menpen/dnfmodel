"""角色上下文. 环境变量 XGY_ROLE=角色目录名. 700 画布 = 游戏世界坐标 + 100; 成品 500x500.
B_(i) 光身子  O_(i) 穿默认装  WP(武器,层,i) 默认武器层  HD 头心  PAL 色板  SHEET 定妆图"""
from paths import *
import pickle
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy import ndimage as N
NAME=os.environ.get('XGY_ROLE') or ''
if not NAME: raise 人话('没有指定角色')
RD=role_dir(NAME); CFG=jload(RD/'角色.json'); JD=ROOT/'职业库'/CFG['职业']; JOB=jload(JD/'资料.json'); OUT=WORK/NAME; NF=JOB['帧数']; BG=(128,128,128); GB=(120,125,130)
def font(z,bold=False):
    for f in(('msyhbd.ttc','msyh.ttc') if bold else ('msyh.ttc','simhei.ttf')):
        try: return ImageFont.truetype(f,z)
        except OSError: pass
    return ImageFont.load_default(z)
FT=font(22)
# ---------- 画布工具 ----------
def put(f):
    o=np.zeros((700,700,4),np.uint8)
    if f is None: return o
    x,y,a=f; o[y+100:y+100+a.shape[0],x+100:x+100+a.shape[1]]=a; return o
def over(a,b):
    o=a.astype(float).copy(); t=b[...,3:]/255.; o[...,:3]=b[...,:3]*t+o[...,:3]*(1-t); o[...,3:]=np.maximum(o[...,3:],b[...,3:]); return o.astype(np.uint8)
def bb(m): ys,xs=np.where(m); return int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1
def crop(a): x0,y0,x1,y1=bb(a[...,3]>0); return a[y0:y1,x0:x1]
def flatten(a,z): return np.where(a[...,3:]>0,a[...,:3],128).astype(np.uint8).repeat(z,0).repeat(z,1)
def paste(S,a,x,y,z): im=Image.fromarray(np.ascontiguousarray(a)).resize((a.shape[1]*z,a.shape[0]*z),0); S.paste(im,(x,y),im)
def up(q): F=np.zeros((700,700,4),np.uint8); F[100:600,100:600]=q; return F
def native(F): q=F[100:600,100:600].copy(); q[...,3]=np.where(q[...,3]>0,255,0); q[q[...,3]==0]=0; return q
def rd(f): return np.array(Image.open(f).convert('RGBA'))
# ---------- 原版(只读游戏, 缓存在工作区) ----------
import origin
def B_(i): return put(origin.body(JOB)[i])
def O_(i): return up(rd(origin.frames(JOB)/f'{i:04d}.png'))
def WP(k,l,i): return put(origin.weapons(JOB)[k,l][i])
# ---------- 定妆 ----------
EXT=C.get('外部数据',{}).get(NAME,{})      # 放在包外的数据(定妆图/录像/任务), 路径写在 配置.json
def sheet_file(t):
    for f in(OUT/'定妆'/f'{t}.png',RD/'定妆'/f'{t}.png',p(EXT[t]) if EXT.get(t) else None):
        if f and f.is_file(): return f
    return None
def sheet(t):
    f=sheet_file(t)
    if not f: raise 人话(f'{NAME} 还没有选定的定妆图“{t}”。先做：新工艺.cmd 定妆画布 {NAME}')
    return np.load(f) if f.suffix=='.npy' else rd(f)
_pal=None
def pal():
    global _pal
    if _pal is None: _pal=np.unique(np.concatenate([a[a[...,3]>0][:,:3] for a in(sheet(t) for t in CFG['落格'].get('色板来自',['正面','背面']))]),axis=0).astype(int)
    return _pal
_i=lambda d:{int(k):tuple(v) for k,v in d.items()}
HD=_i(JOB.get('头心',{})); HDL={**{k:(v[0]+CFG['落格'].get('头心偏移',[0,0])[0],v[1]+CFG['落格'].get('头心偏移',[0,0])[1]) for k,v in HD.items()},**_i(JOB.get('落格头心',{}))}; HDV={**HD,**_i(JOB.get('落格头心',{})),**_i(JOB.get('看图头心',{}))}      # 原始 / 落格用 / 看图用
SEGS=jload(RD/'分段.json') if (RD/'分段.json').is_file() else {k:JOB[k] for k in('分段','沿用')}
def seg(no):
    k=[k for k in SEGS['分段'] if k.split('_')[0].startswith(no) and k[:len(no)]==no]
    if not k: raise 人话(f'{NAME} 没有编号 {no} 的段。现有：'+'、'.join(SEGS['分段']))
    return k[0]
def asset(kind,name):
    """先找工作区新做的, 再找角色目录, 最后找 配置.json 里登记的包外数据"""
    for d in[OUT/kind,RD/kind,*(p(x) for x in EXT.get(kind,[]))]:
        if (d/name).is_file(): return d/name
    return None
def task(k):
    """优先读同名任务，避免拆段后读到旧窗口和时间表。旧录像的任务可能只有段号相同。"""
    for d in[OUT/'任务',RD/'任务',*(p(x) for x in EXT.get('任务',[]))]:
        exact=d/f'{k}.json'
        if exact.is_file(): return jload(exact)
        for f in sorted(d.glob(k[:2]+'*.json')) if d.is_dir() else []:
            if f.name[2] not in '._' and 'api' not in f.name: return jload(f)
    raise 人话(f'段 {k} 还没有任务文件。先运行：新工艺.cmd 准备 {NAME} {k[:2]}')
_H=None
def hook(name,default=None):
    """替换默认做法: 先看 角色/钩子.py, 再看 职业库/原版修正.py, 都没有就用默认"""
    global _H
    if _H is None:
        import importlib.util as U; _H=[]
        for f in(RD/'钩子.py',JD/'原版修正.py'):
            if f.is_file(): q=U.spec_from_file_location(f.stem,f); m=U.module_from_spec(q); _H.append(m); sys.modules[f.stem]=m; q.loader.exec_module(m)
    for m in _H:
        if hasattr(m,name): return getattr(m,name)
    return default
