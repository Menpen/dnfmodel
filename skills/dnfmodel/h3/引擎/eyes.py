"""补眼. 录像落成 1 倍像素以后, 眼睛常糊成一条深线, 眼白和瞳色没了. 这里照定妆正面图把眼睛抄回去:
先在定妆图上找到眼睛(睫毛、眼白、瞳、远处那只眼), 再拿定妆的头当模板, 在每帧的头心附近对位(朝左用镜像), 对得准才抄, 对不准的一格不动, 只列出来.
形状和颜色只取自定妆图. 每次合成都从落格结果重新补, 不会越补越花.
和人工逐帧定的眼位比过(11 个角色 1716 帧): 自己补上六成, 其中 97% 和人工差在 1 格以内; 剩下的建议位置也多半是对的, 所以要看对照图把它们定下来.
角色.json 修补 里的写法:  "引擎:补眼" 补有把握的   "引擎:补眼=只看" 一格不动, 只出对照图. 放在 引擎:沿用 前面, 沿用的帧就跟着有眼睛
角色.json 可选:  "补眼":{"把握":36, "朝左":0, "眼":{"睫":[[行,列]…],"眼":[[行,列]…],"远":[[行,列]…]}}
  把握  脸差不超过它才自动补    朝左:0  两只眼不一样(眼罩、刘海盖住一只), 朝左的帧不能用镜像, 不自动补    眼  行、列照 审图/补眼_定妆.png 边上的数字; 不写就自动找
看过图要改的帧写 角色目录/补眼.json:  {"12-19":1, "30":0, "41":[1,0], "55":[0,-1,"左"]}      1 照建议补 / 0 不补 / [右移,下移] 从建议挪几格, 可以连朝向一起指定"""
from ctx import *
O=CFG.get('补眼',{}); LIM=O.get('把握',36); D=OUT/'审图'; LUM=np.array([.299,.587,.114])
def skinlike(c): r,g,b=[c[...,k].astype(float) for k in(0,1,2)]; return (r>195)&(r>=g)&(g>b-2)&(r-b>14)&(r-b<105)&(g>135)
# ---------- 定妆图上的眼睛 ----------
def anchor(T):
    """定妆图和待机素体对齐 -> 头心在定妆(裁边)图的 (行,列)"""
    i=JOB['待机帧']; b=B_(i)[...,3]>0; x0,y0,x1,y1=bb(b); m=T[...,3]>0; h,w=m.shape; best=None
    for dy in range(-6,10):
        for dx in range(-30,31):
            oy,ox=y1-h+dy,(x0+x1)//2-w//2+dx; s=b[oy:oy+h,ox:ox+w]; c=(s&m).sum()/b.sum()-.25*(m&~s).sum()/m.sum()-.002*(abs(dy)+abs(dx)); best=max(best or (-9,),(c,oy,ox))
    return HD[i][1]-best[1],HD[i][0]-best[2]
def detect(T,hc):
    """上面一条深睫毛, 下面左白右瞳, 再下面是脸 -> {睫,眼,远:[(行,列)]} 或 None"""
    a=T[...,:3].astype(float); on=T[...,3]>0; L=a@LUM; sat=a.max(-1)-a.min(-1); sk=on&skinlike(a); y0,x0=max(0,hc[0]),max(0,hc[1]-2); f=a[y0:hc[0]+9,x0:hc[1]+9][sk[y0:hc[0]+9,x0:hc[1]+9]]
    if len(f)<6: return None
    u,n=np.unique(f,axis=0,return_counts=True); skin=u[n.argmax()]; white=on&(a.min(-1)>=max(175,skin.min()+12))&(sat<=max(24,.62*(skin.max()-skin.min())))&(L>150); sk&=~white; dark=on&(L<105); iris=on&~sk&~white&((sat>45)|(L<130))&(L<215)&(np.abs(a-skin).max(-1)>45); best=None
    for y in range(max(2,hc[0]-5),min(T.shape[0]-5,hc[0]+7)):
        for x in range(max(1,hc[1]-4),min(T.shape[1]-4,hc[1]+7)):
            if not(white[y,x] and iris[y,x+1]): continue
            yl=y-1 if dark[y-1,x] or dark[y-1,x+1] else y-2 if dark[y-2,x] or dark[y-2,x+1] else None
            if yl is None: continue
            v=3*np.mean([sk[y+j,x+i] for j in(1,2,3,4) for i in(0,1,2)])+.6*dark[yl,x]+.6*dark[yl,x+1]+.5*(int(white[y+1,x])+int(iris[y+1,x+1]))-.35*np.hypot(y-hc[0]-1,x-hc[1]-1.5)
            if best is None or v>best[0]: best=(float(v),x,x+1,yl,3)
    if best is None:      # 没有眼白的画法: 睫毛下面只有一两格瞳色
        for y in range(max(2,hc[0]-5),min(T.shape[0]-5,hc[0]+7)):
            for x in range(max(3,hc[1]-3),min(T.shape[1]-4,hc[1]+8)):
                c=np.mean([sk[y+j,x+i] for j in(1,2,3) for i in(-1,0,1)])
                if not(iris[y,x] and not dark[y,x] and dark[y-1,x] and (dark[y-1,x-1] or dark[y-1,x+1]) and c>=.6): continue
                v=3*c+.6*(sat[y,x]>80)-.35*np.hypot(y-hc[0]-1,x-hc[1]-2.5); l=x
                while x-l<2 and dark[y-1,l-1] and not dark[y,l-1]: l-=1
                if best is None or v>best[0]: best=(float(v),l,x,y-1,2)
    if best is None: return None
    _,x,e,yl,most=best; dk=lambda r:[L[r,c] for c in range(x-1,x+3) if dark[r,c]]
    if yl>1 and len(dk(yl-1))>=2 and np.mean(dk(yl-1))<np.mean(dk(yl))-25: yl-=1      # 上面还有一行更黑的, 那才是睫毛
    rows=[yl+1]
    while e-x<2 and e+1<T.shape[1] and dark[yl,e+1] and any(iris[r,e+1] for r in(yl+1,yl+2)): e+=1
    while len(rows)<most and (white|iris)[rows[-1]+1,x if most==3 else e:e+1].any() and not dark[rows[-1]+1,x:e+1].all(): rows.append(rows[-1]+1)
    ic=[a[r,c] for r in rows for c in range(x,e+1) if iris[r,c]]; far=[]; R=range(e+3,min(T.shape[1]-1,e+8)); cand=[(r,c) for c in R for r in rows if iris[r,c] and min(np.abs(a[r,c]-k).max() for k in ic)<60 and (sk[r,c-1] or sk[r+1,c])]
    if cand: c1=min(c for _,c in cand); far=[q for q in cand if q[1]<=c1+1]; t=min(r for r,_ in far); far+=[(t-1,c) for c in(c1,c1+1) if c<T.shape[1] and dark[t-1,c]]
    else: far=[(yl,c) for c in R if dark[yl,c] and sk[yl,c-1] and sk[yl+1,c] and not dark[yl,c+1] and not dark[yl-1,c]][:1]      # 远处那只眼只有一格睫毛
    return dict(睫=[(yl,c) for c in range(x-1,e+2) if dark[yl,c]],眼=[(r,c) for r in rows for c in range(x,e+1) if on[r,c]],远=sorted(set(far)))
class Eye:
    def __init__(s):
        s.T=crop(sheet('正面')); s.hc=anchor(s.T); q=O.get('眼'); s.own=bool(q); s.q=q={k:[tuple(v) for v in q.get(k,[])] for k in('睫','眼','远')} if q else detect(s.T,s.hc)
        if not q or not q['眼']: s.q=None; return
        s.c=(min(r for r,_ in q['眼']),sorted(c for _,c in q['眼'])[len(q['眼'])//2]); W=np.ones(s.T.shape[:2],np.float32)      # c 参考格
        for r,c in q['睫']: W[r,c]=4
        for r,c in q['眼']+q['远']: W[r,c]=2
        L=s.T[...,:3]@LUM; s.cut=(np.median(L[(s.T[...,3]>0)&skinlike(s.T)])+np.mean([L[v] for v in q['睫']] or [40]))/2; y,x=s.c; s.big=(y-12,y+8,x-12,x+9); s.small=(y-2,y+7,x-4,x+6); s.W=W; s.one=np.ones_like(W); r,c=s.hc; s.skin=max(6,int(skinlike(np.where(s.T[...,3:]>0,s.T[...,:3],0))[max(0,r-9):r+10,max(0,c-9):c+10].sum()))
    def cost(s,F,box,w,m,oys,oxs):
        """定妆的 (0,0) 放在 F 的 (oy,ox) 时差多少, 一次算一片"""
        T=s.T; y0,y1,x0,x1=max(0,box[0]),min(T.shape[0],box[1]),max(0,box[2]),min(T.shape[1],box[3]); t=T[y0:y1,x0:x1].astype(np.float32); w=w[y0:y1,x0:x1]
        if m: t,w,x0=t[:,::-1],w[:,::-1],T.shape[1]-x1
        a=t[...,3]>0; h,k=a.shape; Y,X=oys[0]+y0,oxs[0]+x0; v=np.lib.stride_tricks.sliding_window_view(F[Y:Y+len(oys)-1+h,X:X+len(oxs)-1+k].astype(np.float32),(h,k),axis=(0,1)); b=v[:,:,3]>0
        e=np.minimum(np.abs(v[:,:,:3]-t[...,:3].transpose(2,0,1)).mean(2),80); return (np.where(a&b,e,np.where(a|b,80,0))*w).sum((-1,-2))/(a*w).sum()
    def both(s,F,hd):
        """两个朝向各找最像的位置 -> [(整体差,(行,列,朝左?,脸差,痕迹))]. 整头和脸一起定大概, 再按脸挪 1 格以内"""
        o=[]
        for m in(0,1):
            cx=s.T.shape[1]-1-s.c[1] if m else s.c[1]; oys=np.arange(hd[1]-s.c[0]-8,hd[1]-s.c[0]+9); oxs=np.arange(hd[0]-cx-9,hd[0]-cx+10); A=(s.cost(F,s.big,s.one,m,oys,oxs)+s.cost(F,s.small,s.W,m,oys,oxs))/2; y,x=np.unravel_index(A.argmin(),A.shape); o.append((float(A[y,x]),s.near(F,int(oys[y]),int(oxs[x]),m)))
        return o
    def near(s,F,oy,ox,m,r=1):
        k=np.arange(-r,r+1); B=s.cost(F,s.small,s.W,m,oy+k,ox+k)+1.5*(np.abs(k)[:,None]+np.abs(k)[None]); y,x=np.unravel_index(B.argmin(),B.shape); oy,ox=int(oy+k[y]),int(ox+k[x]); L=F[...,:3]@LUM; X=lambda c:ox+(s.T.shape[1]-1-c if m else c)
        return oy,ox,m,round(float(s.cost(F,s.small,s.one,m,np.array([oy]),np.array([ox]))[0,0]),1),float(np.mean([L[oy+r,X(c)]<s.cut for r,c in s.q['睫']] or [1]))      # 痕迹: 睫毛那几格现在有多少是深的. 一格都没有, 多半对到头发上去了
    def face(s,F,hd): w=F[hd[1]-9:hd[1]+10,hd[0]-9:hd[0]+10]; return int(((w[...,3]>0)&skinlike(w)).sum())/s.skin
    def paint(s,F,v):
        F=F.copy(); oy,ox,m=v[:3]; T=s.T; X=lambda c:ox+(T.shape[1]-1-c if m else c); q=s.q; L=F[...,:3]@LUM; near=q['睫']+q['眼']; e=max(c for _,c in q['眼']); lo=min(c for _,c in q['眼']); last=max(r for r,_ in q['眼'])
        for r,c in near:
            if F[oy+r,X(c),3]: F[oy+r,X(c),:3]=T[r,c,:3]
        for r,c in q['远']:      # 远处那只眼: 那一格是脸, 或者是脸边上糊掉的深色, 才画, 免得画到头发上
            a,b=F[oy+r,X(c)],F[oy+r,X(c-1)]
            if a[3] and (skinlike(a) or (L[oy+r,X(c)]<s.cut and b[3] and skinlike(b))): F[oy+r,X(c),:3]=T[r,c,:3]
        for r,c in [(r,c) for r in range(min(r for r,_ in q['眼']),last+2) for c in(e+1,e+2)]+[(last+1,c) for c in range(lo,e+1)]:      # 眼睛下面和鼻梁这边, 定妆是脸、这里还剩着的深色点, 是原来糊掉的眼睛
            if (r,c) not in q['远'] and T[r,c,3] and skinlike(T[r,c]) and F[oy+r,X(c),3] and L[oy+r,X(c)]<s.cut: F[oy+r,X(c),:3]=T[r,c,:3]
        return F
def marks():
    f=RD/'补眼.json'; o={}
    for k,v in (jload(f) if f.is_file() else {}).items():
        a,_,b=str(k).partition('-')
        if a.isdigit() and (b.isdigit() or not b): o.update({i:v for i in range(int(a),int(b or a)+1)})
        elif k!='说明': raise 人话(f'{rel(f)} 里看不懂“{k}”。左边写帧号 "12" 或一段 "12-19"')
        if v not in(0,1,None) and not(isinstance(v,list) and len(v)>1): raise 人话(f'{rel(f)} 里 "{k}" 写错了：1 照建议补，0 不补，[右移,下移] 从建议挪几格')
    return o
def locate(e,P,mk):
    """-> {帧:(行,列,朝左?,脸差,痕迹)}. 朝向看前后两帧一起定, 差不多像就算朝右(原版大多朝右)"""
    B={i:e.both(P[i],HDV[i]) for i in sorted(P) if i in HDV and (e.face(P[i],HDV[i])>=.35 or mk.get(i))}; o={}
    for i,b in B.items():
        w=[(B[j][0][0]-B[j][1][0],.6**abs(j-i)) for j in range(i-2,i+3) if j in B]; k=mk.get(i); m=int(sum(a*c for a,c in w)/sum(c for _,c in w)>2)
        if isinstance(k,list) and len(k)>2: m=int(k[2]=='左')
        o[i]=b[m][1]
    return o
def step(P,look=False):
    e=Eye(); D.mkdir(parents=True,exist_ok=True); [f.unlink() for f in D.glob('补眼_*.png')]; card(e)
    if not e.q: print(f'  补眼：没在定妆图上认出眼睛，一帧没补。照 {rel(D)}/补眼_定妆.png 边上的数字，把睫毛、眼白和瞳是哪几格写进 角色.json 的“补眼”，再合成一次'); return
    mk=marks(); V=locate(e,P,mk); did=[]; ask=[]; cells=[]
    for i,v in V.items():
        k=mk.get(i); F=P[i]
        if isinstance(k,list): v=(v[0]+k[1],v[1]+k[0],*v[2:])
        ok=k!=0 if k is not None else v[3]<=LIM and v[4]>=.3 and (O.get('朝左',1) or not v[2]); G=e.paint(F,v); cells.append((i,F,G,v,ok,k))
        if ok: did.append(i); P[i]=F if look else G
        elif k is None: ask.append(i)
    pages(e,cells); s='（只看，没有动帧）' if look else ''
    print(f'  补眼{s}：{len(did)} 帧有把握'+('' if look else '，已补')+f'；{len(ask)} 帧没把握，没动'+(f'：{spans(ask)}' if ask else '')+f'；{len(P)-len(did)-len(ask)} 帧看不到脸或写明不补。\n  对照图 {rel(D)}/补眼_01.png …（每帧左边补前，右边补后；红字是没把握的，右边只是建议）。先看 补眼_定妆.png 眼睛认得对不对。\n  要改的写进 {rel(RD)}/补眼.json，再合成一次：{{"12-19":1}} 照建议补，0 不补，[右移,下移] 从建议挪几格')
def spans(a):
    o=[]
    for i in a:
        if o and i==o[-1][1]+1: o[-1][1]=i
        else: o.append([i,i])
    return ' '.join(f'{x}-{y}' if x!=y else str(x) for x,y in o)
# ---------- 对照图 ----------
def card(e):
    """定妆的头放大, 边上标行列, 认出来的眼睛格描框"""
    r,c=e.hc; y0,x0=max(0,r-12),max(0,c-14); b=e.T[y0:r+14,x0:c+18]; z=20; S=Image.new('RGB',(b.shape[1]*z*2+90,b.shape[0]*z+60),GB); d=ImageDraw.Draw(S); f=font(13)
    for k in(0,1): paste(S,b,40+k*(b.shape[1]*z+30),40,z)
    for k in range(b.shape[1]): d.text((42+k*z,22),str(x0+k),font=f,fill='white')
    for k in range(b.shape[0]): d.text((12,42+k*z),str(y0+k),font=f,fill='white')
    d.text((40,2),'定妆正面的头。上面是列，左边是行。右图框：蓝=睫毛 绿=眼白和瞳 黄=远处那只眼'+('' if e.q else '（没认出来）'),font=font(14,True),fill='yellow')
    for k,col in(('睫',(60,140,255)),('眼',(0,230,90)),('远',(255,220,0))):
        for y,x in (e.q or {}).get(k,[]): X,Y=40+b.shape[1]*z+30+(x-x0)*z,40+(y-y0)*z; d.rectangle((X,Y,X+z-1,Y+z-1),outline=col,width=2)
    S.save(D/'补眼_定妆.png')
def pages(e,cells,per=4,rows=6,w=24,h=22,z=9):
    F1=font(14,True); n=per*rows
    for p in range(0,len(cells),n):
        g=cells[p:p+n]; W,H=w*z*2+14,h*z+24; S=Image.new('RGB',(per*W,-(-len(g)//per)*H),(70,76,82)); d=ImageDraw.Draw(S)
        for j,(i,a,b,v,ok,k) in enumerate(g):
            X,Y=j%per*W,j//per*H; x,y=v[1]+(e.T.shape[1]-1-e.c[1] if v[2] else e.c[1])-w//2,v[0]+e.c[0]-h//2; t='照你写的' if k else '写明不补' if k is not None else '' if ok else '没把握'
            d.text((X+4,Y+3),f'{i:04d} {"朝左" if v[2] else "朝右"} 差{v[3]:.0f} {t}',font=F1,fill=(255,255,120) if ok else (255,120,110))
            for q,u in enumerate((a,b)): S.paste(Image.new('RGB',(w*z,h*z),GB),(X+q*(w*z+4),Y+22)); paste(S,u[y:y+h,x:x+w],X+q*(w*z+4),Y+22,z)
        S.save(D/f'补眼_{p//n+1:02d}.png')
