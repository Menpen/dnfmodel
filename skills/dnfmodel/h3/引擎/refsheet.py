"""定妆公用的部分: 落格窗口、去底、锁定、选定. 新角色走 refsheet3(先正面后背面, 见 手册/01);
本文件里的 canvas/draw/land1 是最早那版(一张图左正面右背面), 只为以前的角色留着, 结果不变"""
from ctx import *
import land as L
import tone
Z=8; D=OUT/'定妆'; HI=[1.05,1.0,.95]
def cfg():
    """画布: 每半宽 W 高 H 格, 脚底在第几格"""
    b=bb(O_(JOB['待机帧'])[...,3]>0); s=bb(B_(JOB['待机帧'])[...,3]>0); h=b[3]-b[1]; c=dict(W=64,H=192,foot=172) if h>112 else dict(W=96,H=128,foot=124); return dict(c,h=h,x=(s[0]+s[2])//2-c['W']//2,y=b[3]-c['foot'])
def win(F,c): return F[c['y']:c['y']+c['H'],c['x']:c['x']+c['W']]
def silh(c):
    """背面位置图: 正面素体外扩 1 格的平涂剪影"""
    b=win(B_(JOB['待机帧']),c); m=N.binary_dilation(b[...,3]>0); d=win(O_(JOB['待机帧']),c)[...,3]>0; k=np.where(b[...,3].any(1))[0][-1]-9; m[k:]|=d[k:]; y0=np.where(m.any(1))[0][0]; o=np.zeros_like(b); o[m]=[92,98,112,255]; h=np.zeros_like(m); h[y0:y0+18]=1; o[m&h]=[112,118,132,255]; o[m&~N.binary_erosion(m)]=[52,56,68,255]; return o
def official(n=3,ids=()):
    """本职业官方整身的待机帧, 只当画风标尺看, 不进成品"""
    use_dnf(); from dnf_resources import read_npk; r=[]; f=game()/f"sprite_character_{JOB['class']}_{JOB['equipment']}_avatar_skin.NPK"; import re
    for e in read_npk(f):
        if re.fullmatch(JOB['前缀']+r'_body8\d{4}\.img',e['path'].split('/')[-1]) and e['frame_count']==NF and (not ids or any(e['path'].endswith(f'body{i}.img') for i in ids)):
            try: q=origin._raw(e,game())[JOB['待机帧']]
            except Exception: continue
            if q: r.append(crop(q[2]))
            if len(r)>=n: break
    return r
浅色标尺=(('archer_equipment','ac_body80300',0),('swordman_atequipment','sg_body80100',0),('mage_equipment','mg_body80500',0),('swordman_equipment','sm_body80000',0))
def official_pale():
    """浅色角色的标尺: 官方浅色整身, 看它们怎么放整块白和整块深色. 只从本机游戏读, 不进成品"""
    use_dnf(); from dnf_resources import read_npk; r=[]
    for k,n,i in 浅色标尺:
        try: e=[e for e in read_npk(game()/f'sprite_character_{k}_avatar_skin.NPK') if e['path'].endswith('/'+n+'.img')][0]; r.append(crop(origin._raw(e,game())[i][2]))
        except Exception as x: print('标尺缺一张',n,type(x).__name__)
    return r
def canvas(pale=False):
    c=cfg(); D.mkdir(parents=True,exist_ok=True); W,H=c['W'],c['H']; S=Image.new('RGB',(2*W*Z,H*Z),BG); paste(S,win(O_(JOB['待机帧']),c),0,0,Z); paste(S,silh(c),W*Z,0,Z); S.save(D/'画布.png'); q=(official_pale() if pale else []) or official(); own=[crop(np.load(p(x)) if str(x).endswith('.npy') else rd(p(x))) for x in EXT.get('标尺',[])]; q=own+q
    if q:
        z=6; S=Image.new('RGB',((sum(a.shape[1]+8 for a in q)+8)*z,(max(a.shape[0] for a in q)+8)*z),BG); x=8
        for a in q: paste(S,a,x*z,S.height-(4+a.shape[0])*z,z); x+=a.shape[1]+8
        S.save(D/'标尺.png')
    t=(ENG/'模板/旧版定妆/两视图提示词.txt').read_text('utf-8').replace('@SIZE@',f'{2*W*Z}x{H*Z}').replace('@GRID@',f'{2*W} x {H}').replace('@TALL@',str(c['h'])); f=D/'提示词_1.txt'
    if pale: t=t.replace('FACE: same eye',(ENG/'模板/旧版定妆/浅色画法.txt').read_text('utf-8').strip()+'\nFACE: same eye')
    if not f.is_file(): f.write_text(t,'utf-8')
    print(f'画布 {2*W*Z}×{H*Z}：{rel(D)}/画布.png'+('；画风标尺：标尺.png' if q else '；没找到官方整身，标尺图缺')); print('下一步：\n  1. 照 提示词_1.txt 填好角色特征，复制成 提示词_1..4.txt，每份换一个画法方向（均衡 / 分色 / 明暗 / 细节）\n  2. 有 Codex 桌面版：新工艺.cmd 定妆出图 '+NAME+' --参考 用户的图.png\n  3. 没有 Codex：用别的画图工具照画布画，或让用户给图，存成 '+rel(D)+'/候选_1.png（尺寸和画布一样），再 新工艺.cmd 定妆落格 '+NAME)
def codex():
    b=Path(os.environ.get('LOCALAPPDATA','.'))/'OpenAI/Codex/bin'; q=sorted(b.glob('*/codex.exe'),key=lambda x:x.stat().st_mtime) if b.is_dir() else []
    if q: return q[-1]
    import shutil; w=shutil.which('codex'); return Path(w) if w else None
def draw(refs,which):
    """用 Codex 自带的生图, 每个编号只画一次, 失败就停"""
    import subprocess; x=codex()
    if not x: raise 人话('这台电脑没有 Codex 桌面版，不能自动画定妆图。两个办法：装好并登录 Codex 桌面版；或者请用户提供定妆图，存成 '+rel(D)+'/候选_1.png 后运行 定妆落格。')
    if not refs: raise 人话('要带上用户的参考图：--参考 图片路径')
    ps=sorted(D.glob('提示词_[1-4].txt')); ps=[q for q in ps if not which or q.stem[-1] in which]
    if not ps: raise 人话(f'没有提示词文件，先运行：新工艺.cmd 定妆画布 {NAME}')
    for q in ps:
        n=q.stem[-1]; o=D/f'候选_{n}.png'; t=q.read_text('utf-8').replace('@OUT@',o.name)
        if '【' in t: raise 人话(f'{q.name} 里还有没填的【】。')
        if o.is_file(): print(f'  候选 {n} 已有，跳过'); continue
        im=[y for f in([D/'标尺.png'] if (D/'标尺.png').is_file() else [])+[D/'画布.png']+[Path(r).resolve() for r in refs] for y in('-i',str(f))]; print(f'  画候选 {n}，约 2 分钟…',flush=True)
        r=subprocess.run([str(x),'exec','--skip-git-repo-check','-s','workspace-write','-c','model_reasoning_effort="low"',*im,'--',t],cwd=D,stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',errors='ignore',timeout=900,creationflags=0x08000000); (D/f'候选_{n}.log').write_text(r.stdout+r.stderr,'utf-8')
        if not o.is_file(): raise 人话(f'候选 {n} 没画出来（Codex 没登录、没有生图权限或额度用完都会这样，记录在 {rel(D)}/候选_{n}.log）。不自动重试。')
    print('画完了。下一步：新工艺.cmd 定妆落格 '+NAME)
def biggest(f): l,n=N.label(f,np.ones((3,3))); s=N.sum(f,l,range(1,n+1)); return np.isin(l,[k+1 for k in range(n) if s[k]>=max(25,.004*s.max())])
def holes(M,f):
    """头发手臂围住的灰底也去掉"""
    bg=np.median(np.concatenate([M[:4].reshape(-1,3),M[:,:3].reshape(-1,3)]),0); d=np.abs(M-bg).max(-1); ch=M.max(-1)-M.min(-1); l,n=N.label(f&(d<=14)&(ch<=8)); s=N.sum(l>0,l,range(1,n+1)) if n else []; return f&~np.isin(l,[k+1 for k in range(n) if s[k]>=2])
def sample(im,W,H):
    best=None; g=im.astype(np.float32)
    for oy in range(Z):
        for ox in range(Z):
            b=np.roll(g,(-oy,-ox),(0,1)).reshape(H,Z,W,Z,3)[:,1:7,:,1:7]; v=float(b.std((1,3)).mean())
            if best is None or v<best[0]: best=(v,oy,ox)
    _,oy,ox=best; return np.median(np.roll(im,(-oy,-ox),(0,1)).reshape(H,Z,W,Z,3).transpose(0,2,1,3,4)[:,:,2:6,2:6].reshape(H,W,16,3),2).astype(int)
def noedge(q):
    """轮廓上混进去的背景灰, 换成相邻实色里最暗的"""
    n=0; o=[]
    for a in q:
        a=a.copy(); m=a[...,3]>0; C=a[...,:3].astype(int); b=m&(C.max(-1)-C.min(-1)<=10)&(np.abs(C-128).max(-1)<=16)&N.binary_dilation(~m,np.ones((3,3))); n+=int(b.sum())
        for _ in range(6):
            if not b.any(): break
            c,nb=a.copy(),b.copy()
            for y,x in zip(*np.where(b)):
                t=[(int(a[v,u,:3].astype(int).sum()),tuple(a[v,u])) for v in range(max(0,y-1),y+2) for u in range(max(0,x-1),x+2) if v<m.shape[0] and u<m.shape[1] and m[v,u] and not b[v,u]]
                if t: c[y,x]=min(t)[1]; nb[y,x]=False
            a,b=c,nb
        o.append(a)
    return o,n
def land1(f):
    c=cfg(); W,H=c['W'],c['H']; s=Image.open(f).convert('RGB'); note=[]
    if s.size!=(2*W*Z,H*Z):
        if abs(s.width/s.height-2*W/H)>.02: raise 人话(f'{Path(f).name} 是 {s.width}×{s.height}，和画布 {2*W*Z}×{H*Z} 比例不同。请照画布的版式出图：左正面、右背面、纯灰底。')
        s=s.resize((2*W*Z,H*Z),Image.LANCZOS); note.append('尺寸不同已缩放')
    M=sample(np.array(s),2*W,H); G=[M[:,:W],M[:,W:]]; F=[biggest(holes(m,L.mask(m))) for m in G]
    if any(x[:,[0,-1]].any() for x in F): note.append('!人物碰到画布边或越过中线')
    q,p_=L.quant(G,F,60); q=[L.clean(x,28)[0] for x in q]; q,n=noedge(q); note.append(f'换掉轮廓灰 {n} 格'); ry=bb(win(O_(JOB['待机帧']),c)[...,3]>0)[3]; b0=win(B_(JOB['待机帧']),c)[...,3]>0; o=[]
    for j,x in enumerate(q):
        dy=ry-bb(x[...,3]>0)[3]; b=max((float(((np.roll(x,(dy,dx),(0,1))[...,3]>0)&b0).sum()/b0.sum()),-abs(dx),dx) for dx in range(-8,9)); o.append(np.roll(x,(dy,b[2] if j==0 else 0),(0,1)))
        if j==0: note.append(f'和原版站姿贴合 {b[0]:.2f}'+('（偏低，看腿和手位）' if b[0]<.85 else ''))
    note.append(f'正面高 {crop(o[0]).shape[0]} 格（原版 {c["h"]}）')
    if tone.measure(crop(o[0]))['浅色']>.33: t=[tone.soft_edges(x) for x in o]; o=[x for x,_ in t]; note.append(f'浅色角色，描边换成材质色 {sum(n for _,n in t)} 格')
    m=np.concatenate([x[x[...,3]>0][:,:3] for x in o]); note.append(f'{len(np.unique(m,axis=0))} 色')
    g=0
    for x in o:
        l,k=N.label(x[...,3]==0); e=set(np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]])); C=x[...,:3].astype(int); g+=int(((x[...,3]>0)&(C.max(-1)-C.min(-1)<=4)&(np.abs(C-128).max(-1)<=10)).sum())
    if g: note.append(f'!还有 {g} 格像背景灰，放大看是不是没去干净')
    return o,note
def ver():
    """这个目录是哪一版: 3=新写法 2=正背各一张竖图 1=一张图两面"""
    f=D/'定妆.json'; return jload(f).get('版',2) if f.is_file() else 1
def landall(redo=False,force=False):
    v=ver()
    if v==3: import refsheet3; return refsheet3.landall(redo,force)
    if v==2: import refsheet2; return refsheet2.landall(redo,force)
    if finals() and not force: raise 人话(f'{rel(D)} 里有定稿，不重算。真要重算加 --覆盖定稿。')
    if (D/'正面.png').is_file() and not redo: raise 人话(f'{rel(D)} 已经选定过定妆，不重算。真要重算加 --重做（选定的 正面.png、背面.png 不会变）。')
    import pitch
    fs=sorted(D.glob('候选_[1-9].png'))
    if not fs: raise 人话(f'{rel(D)} 里没有 候选_1.png。先出图，或把用户给的定妆图放进去。')
    I=[('原版',[crop(O_(JOB['待机帧']))],[])]
    for f in fs:
        o,n=land1(f); k=f.stem[-1]; [Image.fromarray(x).save(D/f'落格_{k}_{t}.png') for t,x in zip(('正面','背面'),o)]; im=np.array(Image.open(f).convert('RGB')); ok=pitch.drawn(im[:,:im.shape[1]//2])[0]; print(f'候选 {k}：','，'.join(n)); print('  正面：'+tone.report(crop(o[0]),None,[] if ok else ['没按格画'])); I.append((f'{k} 号',[crop(x) for x in o],n))
    board([(t,q) for t,q,_ in I]); print(f'给用户挑：{rel(D)}/候选总图.png（下面一排是游戏真实大小）。选好后：新工艺.cmd 选定妆 {NAME} 编号')
def board(I):
    z=5; w=[(sum(a.shape[1]+8 for a in q)+8)*z for _,q in I]; h=max(a.shape[0] for _,q in I for a in q); S=Image.new('RGB',(sum(w),(h+12)*z+h+50),GB); d=ImageDraw.Draw(S); x=0
    for (t,q),k in zip(I,w):
        d.text((x+10,6),t,font=font(26),fill=(255,235,90)); u=x+8*z; v=x+10
        for a in q: paste(S,a,u,(h+10-a.shape[0])*z,z); u+=(a.shape[1]+8)*z; paste(S,a,v,S.height-10-a.shape[0],1); v+=a.shape[1]+10
        x+=k
    S.save(D/'候选总图.png')
def cmd(c,*a):
    """告诉 Agent 的下一条命令. 另起的一组要带着 --目录"""
    return ' '.join(['新工艺.cmd',c,NAME,*map(str,a)]+([] if D==OUT/'定妆' else ['--目录',D.name]))
def finals():
    """定稿/ 里锁住的编号. 锁住的落格图不许重算覆盖"""
    f=D/'定稿'/'定稿.json'; return jload(f)['编号'] if f.is_file() else {}
def views(n):
    """n 号有哪几面的落格图. 新写法先选正面、后画背面, 所以允许只有正面"""
    v=[t for t in('正面','背面') if (D/f'落格_{n}_{t}.png').is_file()]; return v if len(v)==2 or v==['正面'] and ver()==3 else []
def lock(ns,why='',force=False):
    """把现在的落格图另存进 定稿/ 并锁住"""
    import shutil,time,hashlib; G=D/'定稿'; G.mkdir(exist_ok=True); q=finals()
    for n in ns:
        V=views(n); f=[D/f'落格_{n}_{t}.png' for t in V]
        if not V: raise 人话(f'{n} 号'+('还没有落格图' if ver()==3 else '正背面落格图不全')+'，不能定稿。')
        h={t:hashlib.md5(x.read_bytes()).hexdigest() for x,t in zip(f,V)}
        if n in q and any(h.get(t,x)!=x for t,x in q[n]['指纹'].items()):
            if not force: raise 人话(f'{n} 号已经定稿，而且现在的落格图和定稿不同。要换掉定稿请加 --覆盖定稿（旧的会留底）。')
            b=G/time.strftime('旧_%m%d_%H%M%S'); b.mkdir(exist_ok=True); [shutil.copyfile(G/x.name,b/x.name) for x in f if (G/x.name).is_file()]; print('旧定稿已留底：'+rel(b))
        [shutil.copyfile(x,G/x.name) for x in f]; q[n]={'指纹':h,'时间':time.strftime('%F %T'),'说明':why or q.get(n,{}).get('说明','')}; print(f'{n} 号已定稿：{rel(G)}')
    jsave(G/'定稿.json',{'编号':q},None)
def pick(n,force=False):
    V=views(n); f=[D/f'落格_{n}_{t}.png' for t in V]
    if not V: raise 人话(f'没有 {n} 号的落格图，先运行 定妆落格。')
    lock([n],force=force)
    import time; M=OUT/'定妆'; M.mkdir(parents=True,exist_ok=True); new={t:x.read_bytes() for t,x in zip(V,f)}; old={t:(M/f'{t}.png').read_bytes() for t in('正面','背面') if (M/f'{t}.png').is_file()}
    if any(old.get(t,v)!=v for t,v in new.items()):
        b=M/time.strftime('旧_%m%d_%H%M%S'); b.mkdir(exist_ok=True); [(b/f'{t}.png').write_bytes(v) for t,v in old.items()]; print('原来选定的已留底：'+rel(b))
        if '背面' not in new: (M/'背面.png').unlink(missing_ok=True)      # 正面换人了, 旧背面不能再配着用
    [(M/f'{t}.png').write_bytes(v) for t,v in new.items()]
    if ver()==3: jsave(D/'定妆.json',dict(jload(D/'定妆.json'),选定=n))
    print(f'已选定 {n} 号。下一步：'+('画它的背面，'+cmd('定妆背面') if len(V)==1 else f'写 描述.json，然后 新工艺.cmd 准备 {NAME} 01'))
