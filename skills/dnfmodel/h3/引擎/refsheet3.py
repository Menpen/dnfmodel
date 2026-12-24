"""定妆: 横图 1536x1024 双人画布, 左边本职业原版, 右边空着让它画. 先画一组正面给玩家挑, 选中后再画那一号的背面.
写法 = 华丽 + 三条防糊规则(成片深色 / 花纹集中大面干净 / 笔画至少一整格). 提示词由 清单.json 自动拼, 模板在 模板/定妆*.
目录里 定妆.json 的 版=3. 以前的角色走 refsheet2.py、refsheet.py, 结果不变"""
from ctx import *
import refsheet as R, land as L, tone, pitch, re, time
from clean2 import _lab
PW,PH=1536,1024; T=ENG/'模板'; VIEW=('正面','背面'); K3=np.ones((3,3))
def cfg():
    """格子大小: 原版 116 格以内用 8 像素; 再高的职业加上头饰放不下, 用 6 像素. 两种都真画验证过"""
    b=bb(O_(JOB['待机帧'])[...,3]>0); h=b[3]-b[1]; z=8 if h<=116 else 6; return dict(版=3,格=z,W=PW//z,H=PH//z,脚=PH//z-4,h=h)
def board(a,c):
    """1 倍小人放进左半边: 居中, 脚底在第 c['脚'] 行, 右半边空着 -> (画布, 左边小人的右缘像素)"""
    a=crop(a); z=c['格']; x=(c['W']//2-a.shape[1])//2; y=c['脚']-a.shape[0]
    if x<1 or y<0 or x+a.shape[1]>c['W']//2-2: raise 人话(f'小人 {a.shape[1]}×{a.shape[0]} 格，放不进画布的左半边（{c["W"]//2}×{c["H"]} 格）')
    S=np.full((PH,PW,3),128,np.uint8); k=flatten(a,z); S[y*z:y*z+k.shape[0],x*z:x*z+k.shape[1]]=k; return Image.fromarray(S),(x+a.shape[1])*z
# ---------- 官方整身: 画风标尺和头大小的范围. 只从本机客户端读待机一帧, 不存原图不进成品 ----------
def outfits(J,ids=None):
    """某职业的官方整身 {编号: (x,y,图)}"""
    use_dnf(); from dnf_resources import read_npk,ImgArchive; g=game(); f=g/f"sprite_character_{J['class']}_{J['equipment']}_avatar_skin.NPK"; o={}
    for e in read_npk(f) if f.is_file() else []:
        m=re.fullmatch(J['前缀']+r'_body(8\d{4})\.img',e['path'].split('/')[-1])
        if not m or m[1] in o or ids and m[1] not in ids or e['frame_count']!=J['帧数']: continue
        try:
            with open(g/e['npk'],'rb') as h: h.seek(e['offset']); im=ImgArchive(h.read(e['length']))
            q=im.resolve(J['待机帧']); a=np.array(im.image(J['待机帧']).convert('RGBA')) if q['width']>1 else None
        except Exception: continue
        if a is not None and len(np.unique(a[a[...,3]>0][:,:3],axis=0))>=16: o[m[1]]=(q['x'],q['y'],a)      # 剪影、骨架人偶颜色很少, 不要
    return o
def ruler(kind,n=5):
    """按类型挑 n 套华丽的官方整身: 先看表, 本职业的排前面; 表里的客户端没有, 就从本职业里挑明暗最丰富的"""
    J={}
    for f in (ROOT/'职业库').glob('*/资料.json'): j=jload(f); J[j['前缀']]=j
    q=sorted(jload(T/'定妆标尺.json')[kind],key=lambda k:k[:2]!=JOB['前缀']); r=[]
    for k in q:
        if len(r)<n and k[:2] in J: r+=[crop(v[2]) for v in outfits(J[k[:2]],[k[2:]]).values()]
    if len(r)<3:
        more=[crop(v[2]) for v in outfits(JOB).values()]; more=[(tone.facts(a)['细节'],i,a) for i,a in enumerate(more) if a.shape[1]<=110 and tone.facts(a)['大块平涂']<=.54]; r+=[a for _,_,a in sorted(more,key=lambda t:-t[0])][:n-len(r)]
    r=r or [crop(O_(JOB['待机帧']))]; z=6; S=Image.new('RGB',((sum(a.shape[1]+8 for a in r)+8)*z,(max(a.shape[0] for a in r)+8)*z),BG); x=8
    for a in r: paste(S,a,x*z,S.height-(4+a.shape[0])*z,z); x+=a.shape[1]+8
    return S,len(r)
def _head(m,chin,cx,bw):
    """头顶到下巴, 逐行取穿过头中心的那一段. 比半个光头还窄的行(羽毛、呆毛)不算 -> (宽,高)"""
    w=[]
    for y in range(chin):
        k=np.where(m[y,cx-3:cx+4])[0]; a=b=cx-3+int(k[len(k)//2]) if len(k) else 0
        if len(k):
            while m[y,a-1]: a-=1
            while m[y,b+1]: b+=1
        w.append(b-a+1 if len(k) else 0)
    k=np.where(np.array(w)>=.55*bw)[0]; return (int(np.percentile(w[k[0]:],75)),chin-int(k[0])) if len(k) else (0,0)
_hr=None
def headroom():
    """-> (下巴行, 头中心列, 光头宽, 官方头宽上限, 官方头高上限), 700 画布坐标"""
    global _hr
    if _hr is None:
        t=jload(T/'脸模板.json').get(JOB['前缀'],dict(头高=15,头宽=13)); b=B_(JOB['待机帧'])[...,3]>0; y=int(np.where(b.any(1))[0][0]); k=np.where(b[y+3])[0]; chin,cx,bw=y+t['头高'],int((k[0]+k[-1])//2),t['头宽']
        q=[_head(put(v)[...,3]>0,chin,cx,bw) for v in outfits(JOB).values()]; d=_head(O_(JOB['待机帧'])[...,3]>0,chin,cx,bw)
        def top(i,add): v=[x[i] for x in q if x[i]] or [0]; v=[x for x in v if x<=1.35*np.median(v)]; return max(int(np.percentile(v,80)),d[i],(bw,t['头高'])[i]+add)
        _hr=(chin,cx,bw,top(0,5),top(1,2))
    return _hr
# ---------- 画布、清单 ----------
def keep_refs(refs):
    """玩家的参考图留一份在 参考/, 以后再抽、画背面不用再带. 换了参考图, 旧的挪到 参考/旧/"""
    d=R.D/'参考'
    if refs:
        new=[]
        for r in refs:
            f=Path(r).expanduser().resolve()
            if not f.is_file(): raise 人话(f'找不到参考图：{r}')
            try: im=Image.open(f).convert('RGBA'); w=Image.new('RGBA',im.size,(255,255,255,255)); w.alpha_composite(im); im=w.convert('RGB'); im.thumbnail((2048,2048),Image.LANCZOS); new.append(im)
            except OSError: raise 人话(f'这个文件不是能打开的图片：{f.name}')
        d.mkdir(parents=True,exist_ok=True); old=sorted(d.glob('参考_*.png'))
        if len(old)!=len(new) or any(np.array(Image.open(a).convert('RGB')).tobytes()!=np.array(b).tobytes() for a,b in zip(old,new)):
            if old: b=d/'旧'/time.strftime('%m%d_%H%M%S'); b.mkdir(parents=True,exist_ok=True); [x.rename(b/x.name) for x in old]
            for i,im in enumerate(new,1): im.save(d/f'参考_{i}.png')
    return sorted(d.glob('参考_*.png'))
def canvas(refs=()):
    D=R.D; c=cfg(); D.mkdir(parents=True,exist_ok=True); im,_=board(O_(JOB['待机帧']),c); im.save(D/'画布_正面.png'); f=D/'定妆.json'; jsave(f,{**(jload(f) if f.is_file() else {}),**c}); q=D/'清单.json'; keep_refs(refs)
    if not q.is_file(): q.write_text((T/'定妆清单.json').read_text('utf-8'),'utf-8')
    k=[ruler(t) for t in('浅','中','深')]; [s.save(D/f'标尺_{t}.png') for t,(s,_) in zip(('浅','中','深'),k)]
    print(f'画布：{rel(D)}/画布_正面.png（1536×1024，每格 {c["格"]} 像素，左边是本职业原版，右边留给新角色）\n画风标尺：标尺_浅/中/深.png（从本机客户端临时读的官方时装，各 {min(n for _,n in k)} 套，只给画图时看）\n下一步：对着玩家的参考图填 {rel(q)}，再 {R.cmd("定妆出图",*([] if keep_refs(()) else ["--参考 图"]))}')
def form():
    """读清单, 没填好就说清楚哪几项"""
    f=R.D/'清单.json'; q=jload(f)
    if '识别点' in q: raise 人话(f'{rel(f)} 是旧写法的清单。换个目录按新写法来：定妆画布 {NAME} --目录 新写法')
    kind=str(q.get('类型',{}).get('填','')).strip(); bad=[] if kind in('浅','中','深') else ['类型（只能写 浅、中、深）']; v={}
    for k,x in q.items():
        if not isinstance(x,dict) or k in('类型','可选'): continue
        s=str(x.get('填','')).strip().strip('.;；。 '); skip=k==('成片亮色' if kind!='深' else '成片深色'); v[k]=s
        if skip: continue
        if not s or '【' in s: bad.append(k)
        elif s==str(x.get('例子','')).strip('. ') and k not in('类型','瞳色'): bad.append(k+'（还是例子原文）')
    if bad: raise 人话(f'{rel(f)} 还没填好：{"、".join(bad)}。每项的“提示”和“例子”写着怎么填。')
    none=lambda s:s.lower() in('none','no','无','没有'); v={k:'' if none(s) and k.startswith('只在') else s for k,s in v.items()}; return kind,v,{k:str(s).strip() for k,s in q.get('可选',{}).items() if k!='提示'}
def prompt(n,t):
    c=jload(R.D/'定妆.json'); kind,v,o=form(); B=t=='背面'; F=jload(T/'定妆分支.json'); g=jload(T/'脸模板.json').get(JOB['前缀'],{}); b=bb(B_(JOB['待机帧'])[...,3]>0); a,w=v['只在自己右边'],v['只在自己左边']
    a,w=(w,a) if B else (a,w)      # 从背后看, 左右对调
    side='; '.join(f'at screen-{k} only: {s}' for k,s in(('left',a),('right',w)) if s); hn={5:'fifth',6:'sixth',7:'seventh',8:'eighth',9:'ninth'}.get((b[3]-b[1])//g.get('头高',15),'seventh')
    d=dict(OUT=f'候选_{n}_{t}.png',WHO=v['人物'],DESIGN=v['完整设计'],SIDES=f' ONE-SIDED ITEMS, never mirrored and never doubled, {side}.' if side else '',HEADN=hn,RICH=v['逐材质明暗'],ORN=v['花纹'],ANCHOR=F['成片'][kind].replace('@',('whichever of these are visible from behind, ' if B else '')+v['成片亮色' if kind=='深' else '成片深色']),CALM=v['花纹集中'],
        FACE=o.get('脸') or F['脸']['男' if g.get('男') else '女'].replace('@',v['瞳色']),MORE='\nTHIS GROUP: '+o['多说一句'] if o.get('多说一句') else '',BACK=v['背面'],HANDS=o.get('背面的手') or F['背面的手'],Z=c['格'],W=c['W'],H=c['H'],SCALE=' '+F['小格子'].replace('@',str(c['h'])) if c['格']<8 else '')
    s=(T/f'定妆提示词_{t}.txt').read_text('utf-8')
    for k,x in d.items(): s=s.replace(f'@{k}@',str(x))
    return kind,s
# ---------- 出图 ----------
def nums(): return sorted({int(m[1]) for f in R.D.glob('候选_*_正面.png') if (m:=re.fullmatch(r'候选_(\d+)_正面',f.stem))})
def paint(todo,text=False):
    """todo=[(编号,面,画布)]. 最多 4 张同时画, 每张只画一次, 失败照实说不自动重试. text=只写提示词和附图清单"""
    D=R.D; refs=keep_refs(())
    if not refs: raise 人话(f'还没有玩家的参考图：加上 --参考 图片路径')
    J=[]
    for n,t,cv in todo:
        kind,s=prompt(n,t); (D/f'提示词_{n}_{t}.txt').write_text(s,'utf-8'); r=D/f'标尺_{kind}.png'
        if not r.is_file(): ruler(kind)[0].save(r)
        J.append((n,t,s,[r,cv,*refs]))
    if text:
        f=D/'出图清单.json'; go=R.cmd('定妆背面',todo[0][0]) if todo[0][1]=='背面' else R.cmd('定妆落格'); jsave(f,dict(说明='每一条单独画一次：按顺序附上“附图”，把“提示词”文件里的话原样交给画图工具，得到的横图（1536×1024）存成“存成”。不要改图、不要裁。全部存好后运行 '+go.split(' ',1)[1],要画的=[dict(编号=n,面=t,提示词=f'提示词_{n}_{t}.txt',附图=[x.relative_to(D).as_posix() for x in im],存成=f'候选_{n}_{t}.png') for n,t,_,im in J])); print(f'没有画图。提示词和附图清单：{rel(f)}（{len(J)} 张）。照清单一张一张画好、按名字存进 {rel(D)}，再 {go}'); return {}
    import subprocess; from concurrent.futures import ThreadPoolExecutor; x=R.codex()
    if not x: raise 人话('这台电脑没有 Codex 桌面版。你自己能画图就加 --只写提示词，照 出图清单.json 一张一张画好再 定妆落格；不能就请玩家装好并登录 Codex 桌面版。')
    print(f'开始画 {len(J)} 张（{"、".join(f"{n} 号{t}" for n,t,_,_ in J)}），同时画，约 2–3 分钟，每张约 3 万 token…',flush=True)
    def one(j):
        n,t,s,im=j; o=D/f'候选_{n}_{t}.png'; t0=time.time()
        try: r=subprocess.run([str(x),'exec','--skip-git-repo-check','-s','workspace-write','-c','model_reasoning_effort="low"',*[y for f in im for y in('-i',str(f))],'--',s],cwd=D,stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',errors='ignore',timeout=900,creationflags=0x08000000); g=r.stdout+r.stderr
        except subprocess.TimeoutExpired: g='等了 15 分钟没有画完'
        (D/f'候选_{n}_{t}.log').write_text(g,'utf-8'); k=re.findall(r'tokens used\s*([\d,]+)',g); ok=o.is_file(); print(f'  {n} 号{t}：'+(f'画好了，{time.time()-t0:.0f} 秒'+(f'，{int(k[-1].replace(",",""))/1e4:.1f} 万 token' if k else '') if ok else f'没画出来，记录在 {rel(D)}/候选_{n}_{t}.log'),flush=True); return ok
    with ThreadPoolExecutor(4) as p: ok=list(p.map(one,J))
    if not any(ok): raise 人话('一张都没画出来。多半是 Codex 没登录、没有画图权限，或额度用完了，看上面的记录。没有自动重试。')
    return {j[:2]:k for j,k in zip(J,ok)}
def draw(refs=(),which=(),more=None,text=False):
    """正面. 默认 1–4 号里还没画的; which=指定编号; more=再抽几张, 编号接着往下排. 已有的一律不覆盖"""
    D=R.D; keep_refs(refs); have=nums(); bad=[w for w in which if not str(w).isdigit() or not 0<int(w)<100]
    if bad: raise 人话(f'编号要写数字：{bad[0]}')
    if more is not None: a=max(have,default=0)+1; ns=list(range(a,a+more))
    else: ns=[int(w) for w in which] or [1,2,3,4]
    old=[n for n in ns if n in have]; ns=[n for n in dict.fromkeys(ns) if n not in have]
    if old: print(f'  {"、".join(map(str,old))} 号已经有了，不重画')
    if not ns: raise 人话(f'要画的编号都有了。再抽一组：{R.cmd("定妆出图","--再抽")}')
    r=paint([(n,'正面',D/'画布_正面.png') for n in ns],text)
    if r: landall()
# ---------- 落格 ----------
def phase(a,z):
    """找最齐的网格偏移 -> (每格中间一块的中位, 每格的全部像素)"""
    H,W=a.shape[0]//z-1,a.shape[1]//z-1; g=a.astype(np.float32); best=None
    for oy in range(z):
        for ox in range(z):
            v=float(g[oy:oy+H*z,ox:ox+W*z].reshape(H,z,W,z,3)[:,1:-1,:,1:-1].std((1,3)).mean())
            if best is None or v<best[0]: best=(v,oy,ox)
    _,oy,ox=best; k=z//4; B=a[oy:oy+H*z,ox:ox+W*z].reshape(H,z,W,z,3).transpose(0,2,1,3,4); return np.median(B[:,:,k:z-k,k:z-k].reshape(H,W,-1,3),2),B
def whole(k):
    """去掉碎渣, 和左边人物漏过来的边"""
    l,j=N.label(k,K3); q=np.bincount(l.ravel(),minlength=2); q[0]=0; return np.isin(l,[i for i in range(1,j+1) if q[i]>=max(25,.004*q.max()) and not (q[i]<.3*q.max() and (l[:,0]==i).any())])
def cutout(m,B,k):
    """抠干净 -> (每格颜色, 人物).
    1. 手臂头发和身体之间围住的灰底: 连成 6 格以上、颜色就是背景灰(离背景 8 以内, 或稍暗但不带颜色). 灰布料都带一点颜色(三通道差 11 以上), 不动
    2. 轮廓格: 只拿格子里不是背景的像素定颜色, 免得混进灰边; 背景占六成以上的格子去掉"""
    bg=np.median(np.concatenate([m[:4].reshape(-1,3),m[-3:].reshape(-1,3),m[:,-3:].reshape(-1,3)]),0); d=np.abs(m-bg).max(-1); l,n=N.label(k&(d<=16)); k=k.copy(); m=m.copy()
    for i in range(1,n+1):
        c=l==i
        if c.sum()>=6 and (np.median(d[c])<=8 or np.ptp(np.median(m[c],0)-bg)<=7): k[c&(d<=14)]=0
    e=k&N.binary_dilation(~k,K3); p=np.abs(B.astype(float)-bg).max(-1)>16; v=p.mean((2,3)); k&=~(e&(v<.4))
    for y,x in zip(*np.where(e&k&(v<.97))): m[y,x]=np.median(B[y,x][p[y,x]],0)
    return m,whole(k)
def vivid(m,q,a,face,n=8):
    """减色会吃掉只有一两格的鲜艳小色(瞳色、宝石). 从脸上偏得最远的开始换回原色, 最多补 n 种. q=刚减完色的图, a=清过孤点的图"""
    c=np.clip(m,0,255); C=_lab(c); d=np.sqrt(((C-_lab(q[...,:3]))**2).sum(-1)); p=(a[...,3]>0)&(c.max(-1)-c.min(-1)>60)&(d>np.where(face,8,11))&~N.binary_dilation(a[...,3]==0,K3); a=a.copy()
    for _ in range(n):
        if not p.any(): break
        y,x=np.unravel_index(np.where(p,d+100*face,0).argmax(),p.shape); u=p&(np.sqrt(((C-C[y,x])**2).sum(-1))<=8); a[u,:3]=(c[y,x]//8).astype(int)*8+7; p&=~u
    return a
def back_quant(m,f,P,差=9.,多=6):
    """背面收色: 并到正面的色板. 正面没有的颜色(色距>差, 12 格以上)另加最多 6 种"""
    X=m[f]; A=_lab(np.clip(X,0,255)); d=np.sqrt(((A[:,None]-_lab(P)[None])**2).sum(-1)); far=d.min(1)>差; Q=P
    if far.sum()>=12:
        from sklearn.cluster import KMeans; k=KMeans(min(多,max(1,int(far.sum())//12)),n_init=4,random_state=0).fit(X[far]).cluster_centers_; Q=np.concatenate([P,(np.clip(k,0,255)//8).astype(int)*8+7]); d=np.sqrt(((A[:,None]-_lab(Q)[None])**2).sum(-1))
    o=np.zeros((*m.shape[:2],4),np.uint8); o[f,:3]=Q[d.argmin(1)]; o[f,3]=255; return o
def land3(n,t,front=None):
    """一张候选 -> (窗口里的 1 倍图, 硬线没过, 提示)"""
    D=R.D; c=jload(D/'定妆.json'); z=c['格']; f=D/f'候选_{n}_{t}.png'; s=Image.open(f).convert('RGB'); H,I=[],[]
    if s.size!=(PW,PH):
        if abs(s.width/s.height-PW/PH)>.02: raise 人话(f'{f.name} 是 {s.width}×{s.height}，要 {PW}×{PH} 的横图（左边原版、右边新角色）')
        s=s.resize((PW,PH),Image.LANCZOS)
    im=np.array(s); x0=max(640,board(O_(JOB['待机帧']) if t=='正面' else front,c)[1]+z); im=im[:,x0:]; m,B=phase(im,z); k=whole(L.mask(m))
    if k.sum()<800: raise 人话(f'{f.name} 右半边没有画出人物')
    ok,thin,a1,a2=pitch.drawn(im)
    if not ok: H.append(f'没按格画，是平滑的插画或糊图（直边 {a1:.0%}、台阶 {a2:.0%}，要 {pitch.直边线:.0%}、{pitch.台阶线:.0%} 以上），落格会糊')
    elif thin: I.append(f'画得比格子细（直边 {a1:.0%}），落格后会软一点，和别的号比着看')
    if max(k[0].sum(),k[-1].sum(),k[:,0].sum(),k[:,-1].sum())>=3: H.append('人物碰到画布边，被切掉了')
    m,k=cutout(m,B,k)
    q=L.quant([m],[k],k=60)[0][0] if t=='正面' else back_quant(m,k,np.unique(front[front[...,3]>0][:,:3],axis=0).astype(int))
    A=L.clean(q)[0]; g=R.biggest(A[...,3]>0); A[~g]=0; X0,Y0=bb(A[...,3]>0)[:2]; a=crop(A); w=R.cfg(); ex=max(0,a.shape[1]+2-w['W']); ex+=ex%2; w=dict(w,W=w['W']+ex,x=w['x']-ex//2); ID=JOB['待机帧']; b0=R.win(B_(ID),w)[...,3]>0; ry=bb(R.win(O_(ID),w)[...,3]>0)[3]
    if a.shape[0]>ry: ry=a.shape[0]
    C=[]
    for x in range(0,w['W']-a.shape[1]+1): p_=np.zeros((max(w['H'],ry),w['W'],4),np.uint8); p_[ry-a.shape[0]:ry,x:x+a.shape[1]]=a; C.append((float(((p_[...,3]>0)[:w['H']]&b0).sum()/b0.sum()),-abs(x+a.shape[1]/2-w['W']/2),x,p_))
    s=max(C,key=lambda t:t[:3]); o=s[3] if t=='正面' else min(C,key=lambda t:-t[1])[3]
    if t=='正面':
        if s[0]<.8: I.append(f'站姿和原版对不上（贴合 {s[0]:.2f}），看腿和手')
        chin,cx,bw,mw,mh=headroom(); y,x=chin-w['y']-ry+a.shape[0]+Y0,cx-w['x']-s[2]+X0; face=np.zeros(k.shape,bool); face[max(0,y-11):y+1,max(0,x-6):x+8]=1; o[ry-a.shape[0]:ry,s[2]:s[2]+a.shape[1]]=crop(vivid(m,q,A,face)); hw,hh=_head(np.pad(o[...,3]>0,((0,0),(4,4))),chin-w['y'],cx-w['x']+4,bw)
        if hw>mw+1 or hh>mh+1: I.append(f'头偏大：宽 {hw} 高 {hh} 格，官方时装一般不过宽 {mw} 高 {mh}（帽子、大发型也算在内，参考图本来就这样可以不管）')
    elif abs(a.shape[0]-crop(front).shape[0])>4: I.append(f'背面高 {a.shape[0]} 格，正面 {crop(front).shape[0]} 格，差得多')
    return o,H,I
def gate(n,t,kind,o,H,I):
    k,r,h,i=tone.gate(crop(o),kind,t=='背面'); f=R.D/'把关.json'; j=jload(f) if f.is_file() else {}; j[f'{n}_{t}']=dict(硬线=H+h,提示=I+i,数={a:round(float(b),3) for a,b in r.items()}); jsave(f,j); return j[f'{n}_{t}']
def say(n,t,j): print(f'  {n} 号{t}：'+('可以给玩家看' if not j['硬线'] else '建议重画：'+'；'.join(j['硬线']))); [print('      提示：'+x) for x in j['提示']]
def landall(redo=False,force=False):
    D=R.D; c=jload(D/'定妆.json'); fin=R.finals(); ns=nums(); q=jload(D/'清单.json').get('类型',{}).get('填') if (D/'清单.json').is_file() else None; g=jload(D/'把关.json') if (D/'把关.json').is_file() else {}; S={}
    if not ns: raise 人话(f'{rel(D)} 里没有 候选_1_正面.png。先 定妆出图，或照 出图清单.json 把图存进来。')
    for n in ns:
        S[n]={}
        for t in VIEW:
            f=D/f'落格_{n}_{t}.png'; raw=D/f'候选_{n}_{t}.png'; lock=t in fin.get(str(n),{}).get('指纹',{}) and not force
            if lock or f.is_file() and not redo and not (t=='背面' and S[n].get('新')): o=rd(D/'定稿'/f.name if lock else f); j=g.get(f'{n}_{t}') or gate(n,t,q,o,[],[]); print(f'  {n} 号{t}：'+('已定稿，锁住不重算' if lock else '已有落格图，不重算（要重算加 --重做）'))
            elif raw.is_file():
                try: o,H,I=land3(n,t,S[n].get('正面'))
                except 人话 as e: print(f'  {n} 号{t}：{str(e)[2:]}'); break
                Image.fromarray(o).save(f); j=gate(n,t,q,o,H,I); say(n,t,j); S[n]['新']=t=='正面'
                if t=='正面' and (e:=D/f'落格_{n}_正面_未点眼.png').is_file(): e.unlink(); print('      重算以后眼睛要重新 定妆点眼')
            else: continue
            S[n][t]=o; S[n][t+'把关']=j
    S={n:s for n,s in S.items() if '正面' in s}
    if not S: raise 人话('没有一张能落格，看上面每张的原因。')
    [x.unlink() for x in D.glob('候选总图*.png')]; N_=list(S); fs=[chart({n:S[n] for n in N_[i:i+4]},D/('候选总图.png' if len(N_)<=4 else f'候选总图_{N_[i]}到{N_[i:i+4][-1]}.png')) for i in range(0,len(N_),4)]
    for n,s in S.items():
        if '背面' in s: pair(n,s)
    if c.get('选定'): print(f'现在选定的是 {c["选定"]} 号，'+('正背面都有了' if (OUT/'定妆/背面.png').is_file() else '还缺背面：'+R.cmd('定妆背面')))
    print('给玩家看：'+'、'.join(rel(f) for f in fs)+f'\n请玩家自己挑一个编号，不要替他选。挑好：{R.cmd("选定妆","编号")}。都不满意：把他的话写进清单，再 {R.cmd("定妆出图","--再抽")}')
def back(n=None,redo=False,text=False,refs=()):
    """选中的正面放左边, 右边画同一个人的背面. 落格过关就自动登记, 接着可以 准备"""
    D=R.D; c=jload(D/'定妆.json'); keep_refs(refs); n=str(n or c.get('选定') or ''); f=D/f'落格_{n}_正面.png'; raw=D/f'候选_{n}_背面.png'; sel=n==str(c.get('选定') or '')
    if not n: raise 人话(f'先让玩家挑正面：{R.cmd("选定妆","编号")}')
    if not f.is_file(): raise 人话(f'没有 {n} 号的正面落格图，先 定妆落格。')
    if redo and raw.is_file():
        b=D/time.strftime('废稿_%m%d_%H%M%S'); b.mkdir(); [x.rename(b/x.name) for x in(raw,D/f'落格_{n}_背面.png',D/f'候选_{n}_背面.log') if x.is_file()]; print('原来的背面挪到 '+rel(b))
    front=rd(f); cv=D/f'画布_背面_{n}.png'; board(front,c)[0].save(cv)
    if not raw.is_file():
        if not paint([(int(n),'背面',cv)],text): return
    else: print(f'  {n} 号背面已经有图，直接落格（要重画加 --重画）')
    o,H,I=land3(n,'背面',front); Image.fromarray(o).save(D/f'落格_{n}_背面.png'); j=gate(n,'背面',jload(D/'清单.json')['类型']['填'],o,H,I); say(n,'背面',j); p_=pair(n,{'正面':front,'背面':o}); print(f'放大看：{rel(p_)}。看左右有没有画反、背上有没有长出脸和正面的扣子')
    if not sel: return
    if j['硬线']: print(f'没有自动登记。重画：{R.cmd("定妆背面","--重画")}；看过觉得能用：{R.cmd("选定妆",n)}'); return
    R.pick(n,True)
# ---------- 给玩家看的图 ----------
def scene(w,h,dark):
    """程序画的街景底色, 只用来看人物在亮处和暗处清不清楚"""
    g=np.random.default_rng(5); S=Image.new('RGB',(w,h)); d=ImageDraw.Draw(S); a,b=((28,30,52),(46,44,70)) if dark else ((206,224,236),(236,232,216)); y1=int(h*.8)
    for y in range(y1): t=y/y1; d.line((0,y,w,y),fill=tuple(int(p*(1-t)+q*t) for p,q in zip(a,b)))
    x=-10
    while x<w: k,t=int(g.integers(26,52)),int(g.integers(int(h*.25),int(h*.6))); c=(38,38,62) if dark else (222,214,198); d.rectangle((x,t,x+k,y1),fill=c,outline=(30,30,50) if dark else (204,194,178)); [d.rectangle((x+i,j,x+i+4,j+7),fill=(150,122,70) if dark and g.random()<.35 else (28,28,46) if dark else (190,198,204)) for i in range(7,k-8,12) for j in range(t+9,y1-12,18)]; x+=k+int(g.integers(0,8))
    d.rectangle((0,y1,w,h),fill=(52,48,62) if dark else (188,178,160)); [d.line((0,y,w,y),fill=(40,37,50) if dark else (168,158,140)) for y in range(y1+6,h,11)]; [d.line((x,y1,int((x-w/2)*1.5+w/2),h),fill=(40,37,50) if dark else (168,158,140)) for x in range(-w//2,w+w//2,24)]; return S
def ingame(a,w,h,dark,k=1.84):
    """照游戏的放大方式: 平滑放大 1.84 倍, 贴在街景上"""
    a=crop(a).astype(float); al=a[...,3]/255; s=(round(a.shape[1]*k),round(a.shape[0]*k)); f=lambda c:np.array(Image.fromarray(c.astype(np.float32)).resize(s,Image.BILINEAR)); q=np.dstack([f(a[...,i]*al) for i in range(3)]+[f(al)]); B=np.array(scene(w,h,dark)).astype(float); y,x=h-14-s[1],(w-s[0])//2; B[y:y+s[1],x:x+s[0]]=q[...,:3]+B[y:y+s[1],x:x+s[0]]*(1-q[...,3:]); return Image.fromarray(B.clip(0,255).astype(np.uint8))
def _cols(C,out,title):
    """C=[(大字,小字,小字颜色,图)]. 上排放大 5 倍, 下两排是游戏里的样子(再放大 2 倍看)"""
    z=5; aw=max(crop(a).shape[1] for *_,a in C); ah=max(crop(a).shape[0] for *_,a in C); gw,gh=round(aw*1.84)+24,round(ah*1.84)+34; W=max(aw*z+30,gw*2); X=150; Y=184; H1=ah*z+30; S=Image.new('RGB',(X+len(C)*(W+16)+10,Y+H1+2*(gh*2+16)+20),(244,245,247)); d=ImageDraw.Draw(S); d.text((24,16),title,font=font(34,True),fill=(32,36,43))
    for t,y in(('放大看',Y+20),('游戏里\n亮的地方',Y+H1+36),('游戏里\n暗的地方',Y+H1+gh*2+52)): d.text((20,y),t,font=font(28),fill=(77,86,97))
    for i,(t,u,c,a) in enumerate(C):
        x=X+i*(W+16); a=crop(a); d.text((x+W//2,112),t,font=font(58 if t.isdigit() else 40,True),fill=(20,24,30),anchor='mm'); d.text((x+W//2,160),u,font=font(22),fill=c,anchor='mm'); d.rectangle((x,Y,x+W,Y+H1),fill=(150,154,162)); paste(S,a,x+(W-a.shape[1]*z)//2,Y+H1-15-a.shape[0]*z,z)
        for j in(0,1): S.paste(ingame(a,W//2,gh,bool(j)).resize((W//2*2,gh*2),0),(x,Y+H1+16+j*(gh*2+16)))
    S.save(out); return out
def chart(S,out):
    """候选总图: 最左边本职业原版, 右边每个候选一列, 大号编号"""
    return _cols([('原版','本职业默认的样子',(110,116,126),O_(JOB['待机帧']))]+[(str(n),'建议重画' if s['正面把关']['硬线'] else '',(190,40,30),s['正面']) for n,s in S.items()],out,'挑一个：看着哪个最像、最好看，回编号就行')
def pair(n,s): return _cols([(t,'',(0,0,0),s[t]) for t in VIEW],R.D/f'正背对照_{n}.png',f'{n} 号 正面和背面')
