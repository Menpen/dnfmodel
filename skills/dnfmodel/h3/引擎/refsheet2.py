"""定妆 第二版(定妆.json 版=2): 正面背面各画一张竖图. 只为以前的角色留着, 结果不变. 新角色走 refsheet3.py"""
from ctx import *
import refsheet as R, land as L, tone, pitch
from clean2 import clean2,_lab
PW,PH=1024,1536; T=ENG/'模板/旧版定妆'; VIEW=('正面','背面')
def cfg():
    b=bb(O_(JOB['待机帧'])[...,3]>0); h=b[3]-b[1]; z=min(12,PH//(h+16)); return dict(版=2,格=z,W=PW//z,H=PH//z,脚=PH//z-7,h=h)
def board(a,c,dx=0):
    """1 倍小人 -> 竖画布: 脚底对齐, 左右居中"""
    a=crop(a); z=c['格']; o=np.full((PH,PW,3),128,np.uint8); S=np.full((c['H'],c['W'],3),128,np.uint8); x=(c['W']-a.shape[1])//2+dx; y=c['脚']-a.shape[0]
    if x<0 or y<0: raise 人话(f'底图 {a.shape[1]}×{a.shape[0]} 格，放不进 {c["W"]}×{c["H"]} 的画布')
    m=a[...,3]>0; S[y:y+a.shape[0],x:x+a.shape[1]][m]=a[m][:,:3]; k=S.repeat(z,0).repeat(z,1); oy,ox=(PH-k.shape[0])//2,(PW-k.shape[1])//2; o[oy:oy+k.shape[0],ox:ox+k.shape[1]]=k; return Image.fromarray(o)
def ruler(kind,z,ids=()):
    q=[crop(O_(JOB['待机帧']))]+((R.official(9,ids) if ids else R.official_pale()[:2] if kind=='浅' else R.official(2)) or []); w=sum(a.shape[1]+8 for a in q)+8; S=Image.new('RGB',(w*z,(max(a.shape[0] for a in q)+8)*z),BG); x=8
    for a in q: paste(S,a,x*z,S.height-(4+a.shape[0])*z,z); x+=a.shape[1]+8
    return S
def canvas(base=None):
    """base: None=原版待机和剪影; 或两张 1 倍图(正面,背面)当编辑底图"""
    c=cfg(); D=R.D; D.mkdir(parents=True,exist_ok=True)
    if (D/'定妆.json').is_file() and (D/'候选_1_正面.png').is_file(): raise 人话(f'{rel(D)} 已经有第二版候选了。换个目录再来：--目录 名字')
    if base: q=[rd(x) for x in base]
    else: q=[O_(JOB['待机帧']),R.silh(R.cfg())]
    for t,a in zip(VIEW,q): board(a,c).save(D/f'画布_{t}.png')
    c['底图']=bool(base); jsave(D/'定妆.json',c); f=D/'清单.json'
    if not f.is_file(): f.write_text((T/'清单.json').read_text('utf-8'),'utf-8')
    print(f'画布：{rel(D)}/画布_正面.png、画布_背面.png，每格 {c["格"]} 像素。\n下一步：填 {rel(f)}（把【】换掉），再运行 定妆出图')
def back_base(n):
    """背面底图: 已画好的正面落格后左右翻, 脸涂成头发色. 头顶、肩、腰、衣摆、脚底的行数就和正面一样, 单侧件也已在对的一边"""
    D=R.D; c=jload(D/'定妆.json'); a=crop(land2(n,D)[0][0]).copy(); h=max(1,round(a.shape[0]*.2)); q=a[:h]; v=q[...,:3].astype(int); on=q[...,3]>0
    sk=on&(v@tone.W>120)&(v[...,0]-v[...,2]>25)&(v[...,0]>=v[...,1]+10); u,k=np.unique(q[on&~sk][:,:3],axis=0,return_counts=True)
    if len(u): q[sk,:3]=u[k.argmax()]
    f=D/f'画布_背面_{n}.png'; board(a[:,::-1],c).save(f); return f
# ---------- 提示词 ----------
def face(k,eye,big=False):
    j=jload(ENG/'模板/脸模板.json').get(k)
    if not j: return 'FACE: same eye position as image 1; near eye = dark upper lash, one white square, one iris square; no highlight dot, no blush, no nose line.'
    a,_,b=(eye or 'mid tone / dark tone').partition('/'); r=j['行数']; up,lo=(a,b) if j['上亮'] else (b,a); s=f"FACE: flat skin. The eye line sits {j['眼高比']:.0%} of the way down the bare head (same place as image 1). Near eye: one dark lash line {j['睫']} squares long, directly under it 1 square of white on the left touching {'1 to 2 squares' if big else '1 square'} of iris on the right"
    s+=f', two rows high, the upper iris square {up.strip()}, the lower one {lo.strip()}.' if r==2 else f', one row high, iris {a.strip()}.'
    s+=f" Far eye: {j['瞳距']} squares further right, {'1 to 2 squares' if big else 'one square'} wide, no white." if j['远眼'] else ' The far eye is hidden, only a shadow square.'
    s+=' Brow and lash are one merged dark line sloping down to the nose.' if j['男'] and not j['眉'] else ' A thin brow one or two tones darker than skin, or hidden by the fringe.'
    s+={0:' No mouth.',1:' Mouth: 1 square.',2:' Mouth: 2 squares.'}[min(2,j['嘴'])]; return s+' The fringe never covers the near eye. No highlight dot, no blush, no nose line, no outlined eyeball.'
HANDS_BACK='THIS IS THE BACK OF THE FIGURE: whatever the hands do in front of the body is hidden behind the torso. Only the upper arms and elbows show at the two sides; forearms and hands that are in front in image 2 are NOT drawn, the plain back of the garment is there instead.'
def prompt(n,t):
    D=R.D; c=jload(D/'定妆.json'); q=jload(D/'清单.json'); z=c['格']; bad=[k for k,v in q.items() if k not in('怎么填','方向','标尺款','大眼') and '【' in json_s(v)]
    if n not in q['方向'] or '【' in q['方向'][n]: bad.append(f'方向 {n}')
    if q['类型'] not in('浅','中','深'): bad.append('类型')
    P=jload(T/'色表.json'); bad+=[f'材质“{m}”不在色表里' for m in q['材质'] if m not in P]
    if len(q['识别点'])>5: bad.append('识别点超过 5 条')
    if bad: raise 人话(f'{rel(D/"清单.json")} 还没填好：'+'、'.join(bad))
    B=t=='背面'; ramps='; '.join(f'{P[m][0]} {P[m][1]}' for m in q['材质'])+('; '+q['自定色'] if q['自定色'] else '')
    att='(1) the sprite to edit; '+('(2) the FRONT view of the same character, already approved = copy its hair, garments, trims, colours and hem height exactly; ' if B else '')+f'({3 if B else 2}) official sprites of the same game at the same zoom = the finish to match, never copy their costumes; any further image = the wanted character, design only.'
    task=('Edit image 1: re-pixel this sprite square by square on its own board.' if c['底图'] else 'Repaint image 1 as one sprite of the character described below, in place. Nothing of its old clothes, hair or placement colour remains.')
    if B and c.get('背面底')=='正面': task='Image 1 is the approved front sprite of image 2, flipped left-right: size, position and every row (hair top, shoulders, waist, garment hems, soles) are already right, and one-sided items are already on the correct side. Repaint it in place, on the same rows, as the BACK of the same character. The front details still visible in image 1 (face, collar opening, chest, front belt, front panel) must be replaced by the back of the head and the back of the garments.'
    dim=dict(TASK=task+(' It must be the same character as image 2, seen from behind.' if B else ''),ATTACH=att,Z=z,W=c['W'],H=c['H'],TALL=c['h'],WHO=q['一句话'],VIEW='Seen from behind, back of the head only, no face, feet in the same places as image 1.' if B else 'Facing three-quarters to screen-right.',POINTS='; '.join(f'{i}. {x}' for i,x in enumerate(q['识别点'],1)),CHANGE=(' Items of this list that sit on the front of the body (face, front bows, buttons, buckles, blouse) are NOT visible from behind.' if B else ' CHANGE: '+q['改动'] if q['改动'] else ''),HANDS=('Keep its size, position and feet. '+(q.get('背面的手') or HANDS_BACK)) if B else 'Keep its size, position, standing pose, hands and feet exactly as in image 1.',TRIM=q['镶边'],QUIET=q['留空'],DARK=q['深色放哪'],HAIR=q['头发'],FACE='BACK VIEW: '+q['背面'] if B else (q['眼'] or face(JOB['前缀'],q['瞳色'],q.get('大眼'))),RAMPS=ramps,TONE=jload(T/'明暗分支.json')[q['类型']],DIR=q['方向'][n])
    s=(T/'单面提示词.txt').read_text('utf-8')
    for k,v in dim.items(): s=s.replace(f'@{k}@',str(v))
    if q.get('头尺寸'): s=s.replace('\nCHARACTER: ','\n4. '+q['头尺寸']+'\nCHARACTER: ',1)      # 可选: 头宽头高的硬上限(格)
    return s
def json_s(v): import json; return json.dumps(v,ensure_ascii=False)
def draw(refs,which,views=VIEW):
    """每个编号先画正面, 再拿正面当参考画背面. 每张只画一次"""
    import subprocess; D=R.D; x=R.codex(); q=jload(D/'清单.json'); c=jload(D/'定妆.json')
    if not x: raise 人话('这台电脑没有 Codex 桌面版。请用别的画图工具照 画布_正面.png 画，存成 '+rel(D)+'/候选_1_正面.png、候选_1_背面.png（1024×1536），再运行 定妆落格。')
    if not refs and not c['底图']: raise 人话('要带上用户的参考图：--参考 图片路径')
    if not (D/'标尺.png').is_file(): ruler(q['类型'],c['格'],q.get('标尺款') or ()).save(D/'标尺.png')
    for n in which or [k for k in q['方向']]:
        for t in views:
            o=D/f'候选_{n}_{t}.png'
            if o.is_file(): print(f'  {n} 号{t} 已有，跳过'); continue
            fr=D/f'候选_{n}_正面.png'
            if t=='背面' and not fr.is_file(): raise 人话(f'先有 {n} 号正面，才能画背面。')
            s=prompt(n,t).replace('@OUT@',o.name); (D/f'提示词_{n}_{t}.txt').write_text(s,'utf-8'); cv=back_base(n) if t=='背面' and c.get('背面底')=='正面' else D/f'画布_{t}.png'; im=[y for f in[cv,*([fr] if t=='背面' else []),D/'标尺.png',*[Path(r).resolve() for r in refs]] for y in('-i',str(f))]; print(f'  画 {n} 号{t}，约 1–2 分钟…',flush=True)
            r=subprocess.run([str(x),'exec','--skip-git-repo-check','-s','workspace-write','-c','model_reasoning_effort="low"',*im,'--',s],cwd=D,stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',errors='ignore',timeout=900,creationflags=0x08000000); (D/f'候选_{n}_{t}.log').write_text(r.stdout+r.stderr,'utf-8')
            if not o.is_file(): raise 人话(f'{n} 号{t} 没画出来（没登录、没权限或额度用完，记录在 {rel(D)}/候选_{n}_{t}.log）。不自动重试。')
    print('画完了。下一步：新工艺.cmd 定妆落格 '+NAME)
# ---------- 落格 ----------
def sample(im,z):
    H,W=im.shape[0]//z,im.shape[1]//z; g=im.astype(np.float32); best=None
    for oy in range(z):
        for ox in range(z):
            b=g[oy:oy+(H-1)*z,ox:ox+(W-1)*z].reshape(H-1,z,W-1,z,3)[:,1:-1,:,1:-1]; v=float(b.std((1,3)).mean())
            if best is None or v<best[0]: best=(v,oy,ox)
    _,oy,ox=best; k=z//4; return np.median(im[oy:oy+(H-1)*z,ox:ox+(W-1)*z].reshape(H-1,z,W-1,z,3).transpose(0,2,1,3,4)[:,:,k:z-k,k:z-k].reshape(H-1,W-1,-1,3),2).astype(int)
def grid_note(im,z):
    """这张图是不是像素画 -> (合格, 说明). 格宽只作参考"""
    g=pitch.measure(im)['格宽']; ok,_,a,b=pitch.drawn(im); return ok,f'实际一格约 {g} 像素（要求 {z}）'+('' if ok else f'，直边 {a:.0%}、台阶 {b:.0%} → 不是像素画，建议重画')
def dark_merge(q,差=5.):
    """正背面一起: 深色里肉眼分不开的两三种(色距<差)并成面积最大的一种, 去掉深色大块里的暗花"""
    C=np.concatenate([a[a[...,3]>0][:,:3] for a in q]); u,k=np.unique(C,axis=0,return_counts=True); Y=u@tone.W; i=[j for j in np.argsort(-k) if Y[j]<75]; X=_lab(u); keep=[]; mp={}
    for j in i:
        d=[(float(np.sqrt(((X[j]-X[t])**2).sum())),t) for t in keep]
        if d and min(d)[0]<差: mp[tuple(u[j])]=u[min(d)[1]]
        else: keep.append(j)
    o=[]
    for a in q:
        b=a.copy()
        for c,t in mp.items(): b[(a[...,:3]==c).all(-1)&(a[...,3]>0),:3]=t
        o.append(b)
    return o
def eye(n,x,y,亮,深,宽=1,采用=False):
    """点眼建议. 模板只管眼睛的位置和瞳距; 大眼角色瞳可以 2 格宽. 默认不改落格图, 只出 点眼对照_N.png; 看过神态、确实更好才加 --采用.
    x,y=近眼瞳第一格(裁边后的格坐标, 从 0 数). 只动 睫毛行到瞳下一行, 刘海不动"""
    D=R.D; j=jload(ENG/'模板/脸模板.json')[JOB['前缀']]; f=D/f'落格_{n}_正面.png'; b=D/f'落格_{n}_正面_未点眼.png'
    A=rd(b if b.is_file() else f); old=A.copy(); x0,y0,_,_=bb(A[...,3]>0); a=A[y0:,x0:]; X2=x+j['瞳距']+宽-1; r=j['行数']; box=a[y-1:y+r+1,x-1:X2+宽+1]; v=box[...,:3]@tone.W; C=box[...,:3].astype(int); sk=C[(v>195)&(C[...,0]-C[...,2]>25)&(C[...,0]>=C[...,1]+10)]
    if len(sk)<4: raise 人话('这个位置周围没有皮肤色，坐标不对。坐标是裁掉空白边以后的 右,下，从 0 数')
    u,k=np.unique(sk,axis=0,return_counts=True); sk=u[k.argmax()]; box[...,:3]=sk; up=a[y-2,x-1:X2+宽+1]; up[(up[:,:3]@tone.W)<110,:3]=sk
    L_=(39,47,39); S1=(71,55,47); c=([亮,深] if j['上亮'] else [深,亮]) if r==2 else [亮]; w=max(j['睫'],宽+1); P=[(x-2,y,S1),(x-1,y-1,S1),*[(x+i,y-1,L_) for i in range(w-1)]]; P+=[(x-1,y+i,(255,255,255) if i==0 else (231,231,239)) for i in range(r)]+[(x+t,y+i,c[i]) for i in range(r) for t in range(宽)]
    if j['远眼']: P+=[(X2+i,y-1,L_) for i in range(宽+1)]+[(X2+t,y+i,c[i]) for i in range(r) for t in range(宽)]
    for u_,v_,q in P: a[v_,u_,:3]=q
    H=[crop(old),crop(A)]; S=Image.new('RGB',(2*520,820),(96,190,215)); d=ImageDraw.Draw(S)
    for i,(t,q) in enumerate(zip(('AI 原样','点眼后'),H)):
        h=q[max(0,y-20):y+14]; paste(S,h,i*520+10,40,min(12,500//h.shape[1])); m=Image.fromarray(np.ascontiguousarray(q)).resize((round(q.shape[1]*1.84),round(q.shape[0]*1.84)),2); S.paste(m,(i*520+60,810-m.height),m); d.text((i*520+10,6),t,fill='black',font=font(24))
    S.save(D/f'点眼对照_{n}.png')
    if 采用 and n in R.finals(): raise 人话(f'{n} 号已经定稿，不改。要改先另存一份，改完用 定妆锁定 --覆盖定稿')
    if not 采用: print(f'只出了建议，落格图没动：{rel(D)}/点眼对照_{n}.png。并排看神态，变差就不点；确实更好再加 --采用'); return
    if not b.is_file(): Image.fromarray(old).save(b)
    Image.fromarray(A).save(f); print(f'{n} 号已采用点眼（原样留在 {b.name}）。')
def rare(G,q,差=11.,多=8):
    """减色会吃掉只有几格的鲜艳小色(瞳色、宝石): 减色后偏得太远的鲜艳格换回原色, 最多补 8 种"""
    o=[a.copy() for a in q]; P=[]
    for m,a in zip(G,q):
        c=np.clip(m,0,255); d=np.sqrt(((_lab(c)-_lab(a[...,:3]))**2).sum(-1)); P.append((a[...,3]>0)&(d>差)&(c.max(-1)-c.min(-1)>60)&~N.binary_dilation(a[...,3]==0,np.ones((3,3))))
    X=np.concatenate([m[p] for m,p in zip(G,P)])
    if not len(X): return o
    keep=[]
    for c in np.unique(np.clip(X,0,255)//8*8+7,axis=0,return_counts=True)[0][np.argsort(-np.unique(np.clip(X,0,255)//8*8+7,axis=0,return_counts=True)[1])]:
        if len(keep)<多 and all(np.sqrt(((_lab(c)-_lab(k))**2).sum())>8 for k in keep): keep.append(c)
    K=np.array(keep)
    for m,p,a in zip(G,P,o):
        if p.any(): a[p,:3]=K[((_lab(m[p])[:,None]-_lab(K)[None])**2).sum(-1).argmin(1)]
    return o
def land2(n,D=None):
    D=D or R.D; c=jload(D/'定妆.json'); G=[];note=[];hard=[]
    for t in VIEW:
        w_=c.get('各号格宽',{}); z=w_.get(f'{n}_{t}',w_.get(n,c['格']))
        f=D/f'候选_{n}_{t}.png'
        if not f.is_file(): note.append(f'!缺{t}'); continue
        s=Image.open(f).convert('RGB')
        if s.size!=(PW,PH):
            if abs(s.width/s.height-PW/PH)>.02: raise 人话(f'{f.name} 是 {s.width}×{s.height}，要 {PW}×{PH} 的竖图')
            s=s.resize((PW,PH),Image.LANCZOS); note.append(f'{t}尺寸不同已缩放')
        im=np.array(s); ok,x=grid_note(im,z); note.append(f'{t}：{x}'); hard+=[] if ok else [f'{t}没按格画']; G.append(sample(im,z))
    F=[R.biggest(R.holes(m,L.mask(m))) for m in G]; note+=['!人物碰到画布边' for x in F if x[:,[0,-1]].any()]
    q,_=L.quant(G,F,48); q=rare(G,q); q=[L.clean(x,28)[0] for x in q]; q,k=R.noedge(q); q=dark_merge([clean2(x) for x in q])
    if jload(D/'清单.json')['类型']=='浅' and tone.measure(crop(q[0]))['浅色']>.33: q=[tone.soft_edges(x)[0] for x in q]
    w=R.cfg(); ex=max(0,max(crop(x).shape[1] for x in q)+2-w['W']+1)//2*2+(2 if max(crop(x).shape[1] for x in q)+2>w['W'] else 0); w=dict(w,W=w['W']+ex,x=w['x']-ex//2); b0=R.win(B_(JOB['待机帧']),w)[...,3]>0; ry=bb(R.win(O_(JOB['待机帧']),w)[...,3]>0)[3]; o=[]
    for j,x in enumerate(q):
        a=crop(x)
        if a.shape[1]>w['W'] or a.shape[0]>ry: raise 人话(f'{n} 号{VIEW[j]} {a.shape[1]}×{a.shape[0]} 格，放不进定妆窗口')
        C=[]
        for x0 in range(0,w['W']-a.shape[1]+1):
            p_=np.zeros((w['H'],w['W'],4),np.uint8); p_[ry-a.shape[0]:ry,x0:x0+a.shape[1]]=a; C.append((float(((p_[...,3]>0)&b0).sum()/b0.sum()),-abs(x0+a.shape[1]/2-w['W']/2),x0,p_))
        s=max(C,key=lambda t:t[:3]); o.append(s[3] if j==0 else min(C,key=lambda t:-t[1])[3])
        if j==0: note.append(f'和原版站姿贴合 {s[0]:.2f}'+('（偏低，看腿和手位）' if s[0]<.85 else ''))
    hs=[crop(x).shape[0] for x in o]
    if len(hs)==2 and abs(hs[0]-hs[1])>2: hard.append('正背面身高差超过 2 格'); note.append(f'!正背面身高差 {abs(hs[0]-hs[1])} 格（≤2 才合格）')
    note.append('高 '+'/'.join(str(crop(x).shape[0]) for x in o)+f' 格（原版 {c["h"]}）'); return o,note,hard
def match(b,front,差=9.):
    """背面的颜色并到正面的色板; 正面没有的颜色(色距>差)留着"""
    P=np.unique(front[front[...,3]>0][:,:3],axis=0); u,i=np.unique(b[b[...,3]>0][:,:3],axis=0,return_inverse=True); d=np.sqrt(((_lab(u)[:,None]-_lab(P)[None])**2).sum(-1)); o=b.copy(); o[b[...,3]>0,:3]=np.where((d.min(1)<=差)[:,None],P[d.argmin(1)],u)[i.ravel()]; return o
def landall(redo=False,force=False):
    D=R.D; fin=R.finals(); ns=sorted({f.stem.split('_')[1] for f in D.glob('候选_*_正面.png')})
    if not ns: raise 人话(f'{rel(D)} 里没有 候选_1_正面.png')
    kind=jload(D/'清单.json').get('类型'); I=[('原版',[crop(O_(JOB['待机帧']))])]
    for n in ns:
        g=[D/f'落格_{n}_{t}.png' for t in VIEW]
        if n in fin and not force: o=[rd(D/'定稿'/x.name) for x in g]; print(f'{n} 号：已定稿，锁住不重算（真要重算加 --重做 --覆盖定稿，旧定稿还在 定稿/ 里）')
        elif g[0].is_file() and not redo:
            o=[rd(x) for x in g if x.is_file()]; print(f'{n} 号：已有落格图，不重算（要重算加 --重做）')
            if len(o)==1 and (D/f'候选_{n}_背面.png').is_file(): b=match(land2(n)[0][1],o[0]); Image.fromarray(b).save(g[1]); o.append(b); print('  补上后画的背面，正面没动')
        else:
            o,note,hard=land2(n); print(f'{n} 号：','，'.join(note))
            for t,x in zip(VIEW,o): Image.fromarray(x).save(D/f'落格_{n}_{t}.png')
            if (D/f'落格_{n}_正面_未点眼.png').is_file(): Image.fromarray(o[0]).save(D/f'落格_{n}_正面_未点眼.png'); print('  重算后眼睛要重新 定妆点眼')
            for t,x in zip(VIEW,o): print(f'  {t}：'+tone.report(x,kind,hard if t=='正面' else [],t=='背面'))
        I.append((f'{n} 号',[crop(x) for x in o]))
    R.board(I); print(f'给用户挑：{rel(D)}/候选总图.png。选好后：选定妆 {NAME} 编号')
