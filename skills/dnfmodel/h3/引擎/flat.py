"""大色块平涂的定妆才用得上的三样, 默认全关. 细节多、颜色多(40 色以上)的定妆不要开, 会把花纹吃掉. 都从本角色定妆图现算, 不写死颜色.
角色.json:  "亮部":{"归块":1}              每格同时看“像哪个色”和“邻居是什么色”, 相近的碎色并成片; 眼睛、饰品反差大, 不会被并掉
            "亮部":{"归块":1,"换大块":1}    某色在定妆里只是小点缀, 录像里却铺成大片时, 换成同色系里定妆真正铺大片的深色
            修补 里加 "引擎:描边"           外圈一格统一用定妆里该材质自己的边色, 放在 引擎:沿用 之后; 奶油色衣服和皮肤分不开时写 "亮部":{"皮白线":0}
可调: 并色 24(色板先并掉多近的颜色)  连片 9(越大越成片)  常用 3  换材质 12  没动 14  沿色 10  保鲜 .25  大块倍数 2.5  大块起 14"""
from ctx import *
import colorsys
from collections import Counter
G=np.array([[.299,.5*.701,-.45*.299],[.587,-.5*.587,-.45*.587],[.114,-.5*.114,.45*.886]])*1.1; Y=np.array([.299,.587,.114]); K3=np.ones((3,3))
O=dict(dict(并色=24,连片=9.,常用=3.,大块倍数=2.5,大块起=14,换大块=0,换材质=12.,皮白线=1,没动=14,沿色=10.,保鲜=.25),**CFG.get('亮部',{}))
def fam(c):
    """色系, 深浅都算"""
    h,s,v=colorsys.rgb_to_hsv(*[x/255 for x in c]); h*=360; y=float(np.dot(c,Y))
    if s<.17 or (s<.28 and 225<h<320): return '白' if y>95 else '黑'
    if ((h<33 or h>345) and s<.45 and v>.8) or (h<50 and s<.27 and v>.9): return '肤'
    return '红' if h<20 or h>330 else '金' if h<70 else '绿' if h<170 else '蓝' if h<255 else '紫'
def dist(X,P): return (((X-P)@G)**2).sum(-1)
def _pairs(a):
    """定妆图每个轮廓格 -> (里面的颜色, 边上的颜色)"""
    m=a[...,3]>127; q=np.pad(m,3); c=np.pad(a[...,:3].astype(int),((3,3),(3,3),(0,0))); ed=q&~N.binary_erosion(q); ins=q&~ed
    for y,x in zip(*np.where(ed)):
        nb=[tuple(c[y+j,x+i]) for j in range(-2,3) for i in range(-2,3) if ins[y+j,x+i]]
        if len(nb)>=4: nb.sort(key=lambda k:-np.dot(k,Y)); yield Counter(nb[:max(3,len(nb)//2)]).most_common(1)[0][0],tuple(c[y,x])
_s=None
def style():
    """从定妆读: 用哪些颜色, 各占多少, 每色最大一块多大, 各材质的边色"""
    global _s
    if _s: return _s
    S=[np.pad(crop(sheet(t)),((2,2),(2,2),(0,0))) for t in('正面','背面') if sheet_file(t)]; n=Counter(); big=Counter(); E={}; keep=[]
    for a in S: n.update(map(tuple,a[a[...,3]>0][:,:3].astype(int)))
    for c,_ in n.most_common():                      # 常用的先留; 和已留的太近就并过去
        if all(dist(np.array(c),np.array(k))**.5>=O['并色']*(.6 if fam(c)!='白' else 1) for k in keep): keep.append(c)
    P=np.array(keep); near={c:keep[int(dist(P,np.array(c)).argmin())] for c in n}; cnt=Counter()
    for c,k in n.items(): cnt[near[c]]+=k
    for a in S:
        q=a.copy(); m=a[...,3]>0; q[m,:3]=[near[tuple(c)] for c in a[m][:,:3].astype(int)]
        for c in keep:
            l,k=N.label((q[...,:3]==c).all(-1)&m)
            if k: big[c]=max(big[c],int(np.bincount(l.ravel())[1:].max()))
        for f,e in _pairs(a):
            if np.dot(e,Y)<.8*np.dot(f,Y): E.setdefault(fam(f),Counter())[e]+=1
    edge={}
    for k,v in E.items():                            # 边色取该材质定妆描边里常见色的中间亮度那个
        L=sorted((c for c,z in v.items() for _ in range(z)),key=lambda c:np.dot(c,Y)); mid=np.array(L[len(L)//2]); edge[k]=max(v,key=lambda c:v[c]/sum(v.values())-dist(np.array(c),mid)**.5/60) if len(L)>=8 else None
    _s=dict(P=P,n=np.array([cnt[c] for c in keep],float),big=big,edge=edge,lay=[c for c in keep if big[c]>=20]); return _s
# ---------- 归块 ----------
def quant():
    """一条录像用一份(要记住上一个姿势的颜色, 免得在两档之间来回跳). 用法和 land.quant 相同"""
    prev=[None]
    def f(cs,fgs,k=44,pal=None):
        o=[]
        for c,g in zip(cs,fgs): a,prev[0]=group(c,g,prev[0]); o.append(a)
        return o,pal
    return f
def group(X,f,prev):
    s=style(); P=s['P']; Q=pal(); D=dist(X[:,:,None],P)/20-O['常用']*np.log(s['n']/s['n'].sum()); fq=np.array([fam(c) for c in Q]); fp=np.array([fam(c) for c in P]); D=D+O['换材质']*(fq[dist(X[:,:,None],Q).argmin(-1)][...,None]!=fp)
    cx=X.max(-1)-X.min(-1); D=D+O['保鲜']*np.maximum(0,np.minimum(cx,120)[...,None]-(P.max(1)-P.min(1))-15)**2/20*(cx>40)[...,None]      # 鲜艳的格子不许收到灰一档的颜色
    if prev is not None and prev[0].shape==X.shape:      # 同一格画面没变就偏向上一个姿势的颜色
        same=f&prev[2]&(np.abs(N.uniform_filter(X-prev[0],(3,3,1))).max(-1)<=O['没动']); yy,xx=np.where(same); D[yy,xx,prev[1][yy,xx]]-=O['沿色']
    lab=D.argmin(-1); k=np.array([[.7,1,.7],[1,0,1],[.7,1,.7]])
    for _ in range(6):
        V=np.stack([N.convolve(((lab==i)&f).astype(float),k,mode='constant') for i in range(len(P))],-1); new=(D-O['连片']*V).argmin(-1)
        hard=D.min(-1)+45<np.take_along_axis(D,new[...,None],-1)[...,0]; new=np.where(hard,D.argmin(-1),new)      # 反差大的点(眼睛、嘴、宝石)不许被邻居吞掉
        if (new==lab).all(): break
        lab=new
    o=np.zeros((*f.shape,4),np.uint8); o[f,:3]=P[lab[f]]; o[f,3]=255
    if O['换大块'] and s['lay']:
        for i in np.unique(lab[f]):
            c=tuple(P[i]); lim=max(O['大块起'],O['大块倍数']*s['big'][c]); t=[k for k in s['lay'] if fam(k)==fam(c) and np.dot(k,Y)<95]
            if c in s['lay'] or np.dot(c,Y)>140 or not t: continue
            t=min(t,key=lambda k:dist(np.array(k),np.array(c))); l,n=N.label((lab==i)&f); z=np.bincount(l.ravel()); o[np.isin(l,[j for j in range(1,n+1) if z[j]>lim]),:3]=t
    return o,(X,lab,f)
# ---------- 描边 ----------
def edges(a):
    """每个轮廓格 -> (y,x,紧挨着的里面颜色,自己,附近有哪些色系,附近同色格数). 先看 3x3, 没有再看 5x5"""
    m=a[...,3]>127; q=np.pad(m,3); c=np.pad(a[...,:3].astype(int),((3,3),(3,3),(0,0))); ed=q&~N.binary_erosion(q); ins=q&~ed
    for y,x in zip(*np.where(ed)):
        for R in(1,2):
            nb=[tuple(c[y+j,x+i]) for j in range(-R,R+1) for i in range(-R,R+1) if ins[y+j,x+i]]
            if len(nb)>=2*R-1: break
        if not nb: continue
        nb.sort(key=lambda k:-np.dot(k,Y)); k0=Counter(fam(k) for k in nb).most_common(1)[0][0]; f=next(k for k in nb if fam(k)==k0); e=tuple(c[y,x]); wide=[tuple(c[y+j,x+i]) for j in range(-2,3) for i in range(-2,3) if ins[y+j,x+i]]
        yield y-3,x-3,f,e,{fam(k) for k in wide},sum(max(abs(e[i]-k[i]) for i in(0,1,2))<=16 for k in wide)
def rim(F):
    """外圈一格换成该材质的边色. 轮廓形状不动; 边上本来就是别的材质(金边、绿边)或深色成片时不动"""
    s=style(); x0,y0,x1,y1=bb(F[...,3]>0); x0,y0,x1,y1=max(0,x0-4),max(0,y0-4),x1+4,y1+4; a=F[y0:y1,x0:x1]; o=a.copy(); n=0
    for y,x,f,e,fs,near in edges(a):
        k=fam(f); t=s['edge'].get(k); lf,le=np.dot(f,Y),np.dot(e,Y)
        if t is None or lf<95: continue
        lt=np.dot(t,Y); dark=le<lt-8 and near<3; pale=le>(lf+lt)/2 and fam(e)==k; alien=fam(e) not in fs|{'黑'} and fam(e)!=fam(t)      # alien: 边上冒出里面没有的色系, 是和灰底混出来的脏色
        if (dark or pale or alien) and lt<lf: o[y,x,:3]=t; n+=1
    F[y0:y1,x0:x1]=o; return n
def inner(F,hd=None):
    """手臂压在大片白上时, 皮肤靠白的那一格换成定妆里约 72% 亮的皮肤暗色. 脸和头发附近不动"""
    s=style(); P=s['P']; lit=[c for c in P if fam(c)=='肤']
    if not lit: return 0
    main=max(lit,key=lambda c:s['n'][(P==c).all(1)][0]); hs=lambda c:colorsys.rgb_to_hsv(*[x/255 for x in c]); r=lambda c:np.dot(c,Y)/np.dot(main,Y); T=[c for c in P if (hs(c)[0]*360<33 or hs(c)[0]*360>345) and .3<hs(c)[1]<.6 and .6<r(c)<.88]
    if not T: return 0
    t=min(T,key=lambda c:abs(r(c)-.72)); x0,y0,x1,y1=bb(F[...,3]>0); x0,y0,x1,y1=max(0,x0-2),max(0,y0-2),x1+2,y1+2; a=F[y0:y1,x0:x1]; C=a[...,:3].astype(int); on=a[...,3]>0; u,v=np.unique(C[on],axis=0,return_inverse=True); f=np.array([fam(c) for c in u]); L=u@Y; k=np.zeros(on.shape,int); k[on]=np.where((f=='白')&(L>150),1,np.where((f=='肤')&(L>.88*np.dot(main,Y)),2,0))[v.ravel()]
    l,n=N.label(k==1); z=np.bincount(l.ravel()); q=(k==2)&N.binary_dilation((l>0)&(z[l]>=60))
    if hd: yy,xx=np.mgrid[:on.shape[0],:on.shape[1]]; q&=np.hypot(yy+y0-hd[1],xx+x0-hd[0])>13
    a[q,:3]=t; return int(q.sum())
def outline(P):
    for i in P: P[i]=P[i].copy(); inner(P[i],HDV.get(i)) if O['皮白线'] else 0; rim(P[i])
