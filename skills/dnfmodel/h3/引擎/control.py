"""准备一段: 控制视频(原版动作人偶) + 正/背面参考图 + 提示词 + 任务记录 -> 工作区/角色/任务.  可反复跑"""
from ctx import *
import av
Z,RZ=4,3; FPT=(1,4,4,4,4); TOTAL,IDLE,WARM=37,3,3      # 37 格=124 帧: 待机 3 格 + 预热 3 格 + 每姿势至少 3 格
def spans(seq):
    t=0;k=0;o=[]
    for i,n in seq: L=sum(FPT[(k+j)%5] for j in range(n)); o.append((i,t,t+L)); t+=L;k+=n
    return o,t
def vid(path,fr):
    c=av.open(str(path),'w'); s=c.add_stream('libx264',rate=24); s.height,s.width=fr[0].shape[:2]; s.pix_fmt='yuv420p'; s.options={'crf':'8'}
    for f in fr:
        for q in s.encode(av.VideoFrame.from_ndarray(f,format='rgb24')): c.mux(q)
    for q in s.encode(): c.mux(q)
    c.close()
def cut(F,i,m): x,y=m['org'][str(i)]; return F[y:y+m['h'],x:x+m['w']]
def pic(a,path,w,h):
    c=np.zeros((h,w,4),np.uint8); q=crop(a); t=h-7-q.shape[0]; l=w//2-q.shape[1]//2
    if t<0 or l<0: raise 人话(f'定妆图 {q.shape[1]}×{q.shape[0]} 格，放不进 {w}×{h} 的窗口。在 分段 里把这段的“窗口”加大（宽高都要是 8 的倍数），或在 角色.json 写“取景留边”让它自动定。')
    c[t:t+q.shape[0],l:l+q.shape[1]]=q; Image.fromarray(flatten(c,Z)).save(path)
# ---------- 取景 ----------
# 角色.json “取景留边” 写成 {"身":[左,上,右,下],"头":[左,右,上,下]}: 素体外、头心外各留多少格, 窗口大小按每段实际要占的地方自动定(新角色模板用这种).
# 写成 [左,右,上,下] 或不写: 只在素体外留边, 窗口用 分段 里写的(老角色)
留边=CFG.get('取景留边',[12,5,8,7]); 自动=isinstance(留边,dict) and not(hook('orgs') and hook('orgs').__module__=='钩子')
def ext(i):
    """这一帧要占的框. 头朝下(倒立、翻滚)时头的上下留边对调"""
    b=bb(hook('body',B_)(i)[...,3]>0); l,t,r,d=留边['身']; o=[b[0]-l,b[1]-t,b[2]+r,b[3]+d]
    if i in HD: x,y=HD[i]; l,r,u,d=留边['头']; u,d=(u,d) if y<(b[1]*2+b[3])/3 else (d,u); o=[min(o[0],x-l),min(o[1],y-u),max(o[2],x+r),max(o[3],y+d)]
    return o
def group(ids,w,h):
    """相邻帧合起来放得下就共用一个位置, 放不下才换 -> [[帧],框]"""
    G=[]
    for i in ids:
        e=ext(i)
        if G:
            v=G[-1][1]; q=[min(v[0],e[0]),min(v[1],e[1]),max(v[2],e[2]),max(v[3],e[3])]
            if q[2]-q[0]<=w and q[3]-q[1]<=h: G[-1][0].append(i); G[-1][1]=q; continue
        G.append([[i],e])
    return G
def window(s):
    """这一段的窗口 (宽,高). 整段放得进一个窗口最好; 太大(录得慢)就只保证每帧放得下, 中途换位置. 角色自己的 分段.json 写了更大的, 照写的"""
    w,h=s.get('窗口') or JOB['窗口']
    if not 自动: return w,h
    up=lambda v:-(-int(v)//8)*8; E=[ext(i) for i in s['帧']]; T=[crop(sheet(t)).shape for t in('正面','背面') if sheet_file(t)]; one=ext(JOB['待机帧'])
    W,H=(max(e[k] for e in E)-min(e[k-2] for e in E) for k in(2,3)); lo=(max(128,one[2]-one[0],*(t[1]+2 for t in T)),max(120,one[3]-one[1],*(t[0]+8 for t in T)))
    if max(W,H)>192 or up(W)*up(H)>30000: W,H=(max(e[k]-e[k-2] for e in E) for k in(2,3))
    W,H=up(max(W,lo[0])),up(max(H,lo[1])); return (max(W,w),max(H,h)) if s.get('窗口') and (RD/'分段.json').is_file() else (W,H)
def orgs(ids,w,h):
    f=hook('orgs')
    if f and not 自动: return f(list(ids),w,h)
    if 自动:
        o={}
        for L,(x0,y0,x1,y1) in group(ids,w,h):
            if x1-x0>w or y1-y0>h: print(f'  !! 取景放不下 {L}：要 {x1-x0}×{y1-y0}，窗口 {w}×{h}')
            for i in L: o[i]=(int((x0+x1)//2-w//2),int(y1+2-h))
        return o
    ml,mr,mt,mb=留边; G=[]
    for i in ids:
        b=bb(B_(i)[...,3]>0)
        if G:
            v=G[-1][1]; q=(min(v[0],b[0]),min(v[1],b[1]),max(v[2],b[2]),max(v[3],b[3]))
            if q[2]-q[0]<=w-ml-mr and q[3]-q[1]<=h-mt-mb: G[-1][0].append(i); G[-1][1]=q; continue
        G.append([[i],b])
    return {i:(int((x0-ml+x1+mr)//2-w//2),int(y1+mb-h)) for L,(x0,y0,x1,y1) in G for i in L}
_c={}
def doll(i,tint,coat):
    """参考人偶: 默认装原版裁到素体外扩 2 格; tint=远侧肢体染蓝; coat=原版长衣摆染绿. 角色.json 写了“人偶”就再换色(见 dress.py)"""
    if (i,tint,coat) in _c: return _c[i,tint,coat]
    import dress; own=hook('doll'); o=dress.doll(plain,i,tint,coat) if dress.on() and not(own and own.__module__=='钩子') else plain(i,tint,coat); _c[i,tint,coat]=o; return o
def plain(i,tint,coat):
    own=hook('doll')
    if own: o=own(i,tint,coat)
    else:
        b,of=hook('body',B_),hook('ofull',O_); o=of(i).copy(); f=b(i)[...,3]>0; o[~N.binary_dilation(f,np.ones((3,3)),iterations=2)]=0; m=hook('far') and tint and hook('far')(i)
        if tint and (m is None or m is False): print(f'  提醒：文件 {i} 没标远侧肢体，左右腿可能会录混（在 职业库 的 原版修正.py 里补）')
        elif tint:
            iy,ix=N.distance_transform_edt(~f,return_distances=False,return_indices=True); m=m[iy,ix]&(o[...,3]>0); C=o[...,:3].astype(float); v=np.clip(C@[.3,.59,.11]/255*.6+.4,0,1)[...,None]; o[...,:3]=np.where(m[...,None],v*[60,110,255],C).astype(np.uint8)
        if coat and hook('tails') and i!=JOB['待机帧']:
            m=hook('tails')(i); L=O_(i)[...,:3].astype(float)@[.3,.59,.11]; v=np.clip(L/255*.75+.4,0,1)[...,None]; g=(v*[50,215,90]).astype(np.uint8); o[m,:3]=g[m]; o[m,3]=255
    return o
同色={'blond':'blonde?|gold(?:en)?|yellow','grey':'gr[ae]y|silver','violet':'violet|purple|lavender','red':'red|crimson|scarlet','white':'white|silver'}; 同色.update(blonde=同色['blond'],purple=同色['violet']); _said=[]
def performer(D):
    """描述.json 的 perf、no 空着就用职业自带的. no 里新角色自己也有的去掉(例如都是红头发), 不然会把自己的特征也抹掉"""
    import re,dress; J=JOB.get('原版人偶',{}); q=dress.on() or {}; perf=D.get('perf') or J.get('perf',''); L=[x for x in re.split(r',\s*',D.get('no') or J.get('no','')) if x]
    hit=lambda p:p.startswith('no ') and re.search(r'\b'+r'(?:\s+[\w-]+){0,2}\s+'.join(f'(?:{同色.get(w,re.escape(w))})' for w in p.split()[1:]),D.get('外观',''),re.I); bad=[x for x in L if hit(x)]; say=[]
    if q.get('腿') and not D.get('perf'): perf=re.sub('bare (?:thighs|legs)',{'深':'opaque dark leggings','白':'opaque white full-length tights'}.get(q['腿'],'opaque tights') if isinstance(q['腿'],str) else 'opaque tights',perf)
    if q and not D.get('perf') and set(q)-{'腿'}: say.append('  !! 人偶换过颜色，perf 却空着。照 审图/控制_*.png 里人偶的样子，在 描述.json 写一份 perf')
    if D.get('no'): say+=[f'  !! 描述.json 的 no 里有新角色自己也有的：{"、".join(bad)}。会被一起抹掉，去掉它'] if bad else []
    else: L=[x for x in L if x not in bad]; say.append(f'  no 空着，用职业自带的：{", ".join(L)}'+(f'。新角色自己也有，去掉了：{"、".join(bad)}' if bad else '')+'。还有新角色自己也有的，就在 描述.json 自己写一份 no')
    if not _said: _said.append(1); [print(x) for x in say]
    return perf,', '.join(L)
def green(s):
    """原版长衣摆要不要染绿当参考: 段里标了, 而且新角色也有长摆(描述.json 的“衣摆”). 以前的角色没有这一项, 照旧"""
    f=RD/'描述.json'; return s.get('绿衣摆',0) if (jload(f) if f.is_file() else {}).get('衣摆',1) else 0
def text(k,s):
    f=RD/'描述.json'
    if not f.is_file(): raise 人话(f'缺 {rel(f)}（外观和注意事项的英文描述）。从 引擎/模板/角色模板/描述.json 复制一份再填。')
    D=jload(f); act=D.get('动作',{}).get(k) or JOB['动作描述'].get(k)
    if not act: raise 人话(f'段 {k} 没有动作描述。写进 {rel(f)} 的“动作”。')
    if s.get('背面图') and '背身' in D:
        if D['背身']: act+=' '+D['背身'].strip()
        else: print(f'  提醒：{k} 有背身的姿势，描述.json 的“背身”还空着。写上从背后看得到什么，录出来的背面才像')
    c=green(s); act+=JOB.get('衣摆描述','').replace('@衣摆@',D.get('衣摆') or 'the long coat tails') if c else ''; t=D.get('模板') or (ENG/'模板/提示词.txt').read_text('utf-8'); pt=jload(ENG/'模板/附图说明.json')
    v=dict(PIC=D.get('正背' if s.get('背面图') else '单图') or pt['正背' if s.get('背面图') else '单图'],LOOK=D.get('外观',''),ACTION=act,**{q:D.get(q,'') for q in('X','who','keep')})
    if '@perf@' in t: v['perf'],v['no']=performer(D); v['no']+=', no green cloth' if c else ''
    for a,b in v.items():
        if f'@{a}@' in t and not b: raise 人话(f'描述.json 里还没写“{ {"LOOK":"外观"}.get(a,a) }”。')
        t=t.replace(f'@{a}@',b)
    return t
def make(k):
    s=SEGS['分段'][k]; ids=s['帧']; loop=s.get('循环',0); w,h=window(s); no=k[:2]; o=orgs(ids,w,h); hh=(TOTAL-IDLE-WARM)//len(ids); ID=JOB['待机帧']
    if (w|h)%8: raise 人话(f'段 {k} 的窗口 {w}×{h} 不是 8 的倍数。')
    if hh<3: raise 人话(f'段 {k} 有 {len(ids)} 个姿势，每个不到 3 格会糊。一段最多 10 个姿势，请拆开。')
    q=[(ID,IDLE),(ids[-1] if loop else ids[0],WARM)]+[(i,hh) for i in ids]; r=TOTAL-sum(t for _,t in q); j=0
    while r>0: t=min(hh,r) if loop else r; q.append((ids[j] if loop else ids[-1],t)); r-=t; j+=1
    if ID not in o: o[ID]=orgs([ID],w,h)[ID]
    sp,T=spans(q); D=OUT/'任务'; D.mkdir(parents=True,exist_ok=True)
    m=dict(name=k,role=NAME,w=w,h=h,z=Z,rz=RZ,T=T,spans=sp,first=2,n=len(ids),loop=bool(loop),pic2=s.get('背面图',0),tint=loop,coat=green(s),tokens=TOTAL,hold=hh,org={str(i):v for i,v in o.items()},A=f'{no}_A.png',back=f'{no}_back.png',motion=f'{no}_motion.mp4')
    fr=[]
    for i,a,b in sp: fr+=[flatten(cut(doll(i,int(bool(loop) and i in ids),m['coat']),i,m),RZ)]*(b-a)
    vid(D/m['motion'],fr); pic(sheet('正面'),D/m['A'],w,h); pic(sheet('背面参考') if sheet_file('背面参考') else sheet('背面'),D/m['back'],w,h); t=text(k,s)
    n=len([*av.open(str(D/m['motion'])).decode(video=0)])
    if n!=T: raise 人话(f'控制视频写坏了：应为 {T} 帧，读回 {n} 帧。')
    (D/f'{k}.txt').write_text(t,'utf-8',newline='\n'); jsave(D/f'{k}.json',m,None)
    for i in ids:
        a=int((doll(i,0,m['coat'])[...,3]>0).sum()); c=int((cut(doll(i,0,m['coat']),i,m)[...,3]>0).sum())
        if a!=c: print(f'  !! {k} 文件 {i} 有 {a-c} 格出了窗口，把窗口加大')
    S=Image.new('RGB',(w*3*len(ids),h*3*2),BG); d=ImageDraw.Draw(S)
    for n,i in enumerate(ids): paste(S,cut(O_(i),i,m),n*w*3,0,3); paste(S,cut(doll(i,int(bool(loop)),m['coat']),i,m),n*w*3,h*3,3); d.text((n*w*3+5,3),str(i),fill=(255,255,0),font=FT)
    (OUT/'审图').mkdir(parents=True,exist_ok=True); S.save(OUT/f'审图/控制_{no}.png'); print(f'{k}：{len(ids)} 个姿势，每个 {hh} 格，窗口 {w}×{h}，附背面图 {"有" if m["pic2"] else "无"}，看 {rel(OUT)}/审图/控制_{no}.png'); return m
def main(a):
    ks=[seg(x) for x in a] if a else [k for k,v in SEGS['分段'].items() if not v.get('只供参考')]; [make(k) for k in ks]; print(f'准备好 {len(ks)} 段。先看控制图：姿势、远近腿颜色对不对，再录制。')
if __name__=='__main__': main(sys.argv[1:])
