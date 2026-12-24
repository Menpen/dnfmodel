"""动作视频 -> 1倍像素帧 -> 跨帧处理 -> 自动检查. 取色/去底/收色/清孤点/对时/位移的公式与三个成品角色所用完全相同, 不要改公式."""
from ctx import *
import av
K3=np.ones((3,3)); REACH=4; TH=56; ero=N.binary_erosion
class Role:
    def __init__(s,name,body,ofull,pal,far=None,holds=(),alias=None,eye=None,headh=17,hips=None,rule=True,hair=None,hairlen=30): s.__dict__.update(name=name,body=body,ofull=ofull,pal=pal,far=far,holds=list(holds),alias=alias or {},eye=eye,headh=headh,hips=hips or {},rule=rule,hair=hair,hairlen=hairlen)
# ---------- 单帧: 去灰底 / 收色 / 清孤点 ----------
def mask(m):
    bg=np.median(np.concatenate([m[:4].reshape(-1,3),m[:,:3].reshape(-1,3),m[:,-3:].reshape(-1,3)]),0)
    d=np.abs(m-bg).max(-1); chroma=m.max(-1)-m.min(-1); near=(d<=26)&(chroma<=16)
    lab,_=N.label(near); edge=set(np.unique(np.r_[lab[0],lab[-1],lab[:,0],lab[:,-1]]))-{0}
    fg=~np.isin(lab,list(edge)); l,n=N.label(fg,np.ones((3,3)))
    if n: s=N.sum(fg,l,range(1,n+1)); fg=np.isin(l,[i+1 for i in range(n) if s[i]>=25])
    return fg
def quant(cs,fgs,k=44,pal=None):
    from sklearn.cluster import KMeans; import warnings; warnings.filterwarnings('ignore',module='sklearn')
    X=np.concatenate([c[f] for c,f in zip(cs,fgs)]); w=np.array([.3,.59,.11])**.5
    if pal is None:
        c=KMeans(k,n_init=4,random_state=0).fit(X*w).cluster_centers_/w; pal=np.unique((np.clip(c,0,255)//8).astype(int)*8+7,axis=0)
    out=[]
    for c,f in zip(cs,fgs):
        o=np.zeros((*c.shape[:2],4),np.uint8); d=(((c[f][:,None]-pal[None])*w)**2).sum(-1); o[f,:3]=pal[d.argmin(1)]; o[f,3]=255; out.append(o)
    return out,pal
QUANT0=quant
def clean(o,tol=40):
    """只处理孤点: 与 8 邻都不同色, 且有一个颜色接近的邻居时并过去; 高反差的点(眼睛/饰品)留着"""
    r=o.copy(); H,W=o.shape[:2]; n=0
    for y,x in zip(*np.where(o[...,3]>0)):
        nb=[tuple(o[yy,xx,:3]) for yy in range(max(0,y-1),min(H,y+2)) for xx in range(max(0,x-1),min(W,x+2)) if (yy,xx)!=(y,x) and o[yy,xx,3]]
        me=tuple(o[y,x,:3])
        if not nb or me in nb: continue
        b=min(set(nb),key=lambda q:(max(abs(int(a)-int(c)) for a,c in zip(q,me))-3*nb.count(q)))
        if max(abs(int(a)-int(c)) for a,c in zip(b,me))<=tol: r[y,x,:3]=b; n+=1
    return r,n
def shift(a,dy,dx): return np.roll(a,(dy,dx),(0,1))
def lum(a): return a[...,:3]@np.array([.3,.59,.11])
def mask2(M):
    f=mask(M); bg=np.median(np.concatenate([M[:4].reshape(-1,3),M[:,:3].reshape(-1,3)]),0); d=np.abs(M-bg).max(-1); ch=M.max(-1)-M.min(-1)
    l,n=N.label(f&(d<=26)&(ch<=16)); s=N.sum(l>0,l,range(1,n+1)) if n else []; f&=~np.isin(l,[k+1 for k in range(n) if s[k]>=4])
    f&=~(N.binary_dilation(~f)&(d<=38)&(ch<=20)); l,n=N.label(f,K3); s=N.sum(f,l,range(1,n+1)); return np.isin(l,[k+1 for k in range(n) if s[k]>=12])
def mask_grey(M):
    """灰底同色: 灰裤、灰毛领、银甲和录像的灰底太像, 照上面的门槛会抠出透明洞. 先用上面的结果, 再把“比附近底色偏蓝或明暗差得够”的块补回来"""
    f=mask2(M); w=(~mask(M)).astype(float); g=lambda a:N.gaussian_filter(a,9); D=M.astype(float)-np.stack([g(M[...,k]*w)/np.maximum(g(w),1e-4) for k in range(3)],-1); s=(D[...,2]-(D[...,0]+D[...,1])/2>=5)|(np.abs(D).max(-1)>=12)
    g=f|N.binary_opening(s&~f,np.ones((2,2))); l,n=N.label(N.binary_fill_holes(g)&~g); ys=np.nonzero(g.any(1))[0]; mid=ys[0]+.4*(ys[-1]-ys[0]) if len(ys) else 0; silver=g&(M.mean(-1)>135)&(M.max(-1)-M.min(-1)<30)
    for k in range(1,n+1):
        h=l==k; c=int(h.sum()); r=N.binary_dilation(h,K3)&~h
        if c<=3 or (c<=24 and np.nonzero(h)[0].mean()<mid and silver[r].mean()>=.3): g|=h      # 小孔 / 银甲围住的洞
    l,n=N.label(g,K3); s=N.sum(g,l,range(1,n+1)); return np.isin(l,[k+1 for k in range(n) if s[k]>=12])
GREY=bool(CFG['落格'].get('灰底同色',0)); cutout=lambda M:(mask_grey if GREY else mask2)(M)      # mask2 按名字现取, 角色钩子换了它也认
MASK0=mask2
def phase(R,z):
    g=R.astype(np.float32); return min((float(np.mean([np.roll(q,(-a,-b),(0,1)).reshape(q.shape[0]//z,z,q.shape[1]//z,z,3).std((1,3)).mean() for q in g])),a,b) for a in range(z) for b in range(z))
def legs(b): f=b[...,3]>0; ys,_=np.where(f); T=ys.min()+(ys.max()-ys.min())*.55; g=f.copy(); g[:int(T)]=False; return g
def nc(x,y): x=x-x.mean(); y=y-y.mean(); return float((x*y).sum()/np.sqrt((x*x).sum()*(y*y).sum()+1e-6))
def cover(q,b): m=b[...,3]>0; return float(((q[...,3]>0)&m).sum()/m.sum())
def static(b,b2):
    m2=b2[...,3]>0; C=[]
    for dy in range(-REACH,REACH+1):
        for dx in range(-REACH,REACH+1):
            q=shift(b,dy,dx); s=ero((q==b2).all(-1)&m2,K3); C.append((int(s.sum()),-abs(dy)-abs(dx),dy,dx,s))
    C.sort(key=lambda t:t[:2],reverse=True); used=np.zeros(m2.shape,bool); r=[]
    for n,_,dy,dx,s in C[:6]:
        s=N.binary_dilation(s,K3)&~used
        if s.sum()>=60: r.append((dy,dx,s)); used|=s
    return r
# ---------- 新规则 ----------
def headmask(b,role,at):
    """只取颅脸(不含颈肩, 免得呼吸耸肩被当成头动). at=手工头心(窗口内 y,x); 没给就取最高处往下 headh*0.8 行"""
    m=b[...,3]>0; yy,xx=np.mgrid[:m.shape[0],:m.shape[1]]
    if at is not None: return m&(np.hypot(yy-at[0],xx-at[1])<=.55*role.headh)
    ys,xs=np.where(m); t=ys.min(); cx=np.median(xs[ys<t+4]); return m&(yy<t+.8*role.headh)&(np.abs(xx-cx)<=.7*role.headh)
def headmove(B0,B1,role,at0=None,at1=None):
    """头的平移 (dy,dx); 形状变了(转头/换朝向)返回 None; 没动返回 (0,0)"""
    h1=headmask(B1,role,at1); best=max((int(((shift(B0,dy,dx)==B1).all(-1)&h1).sum()),-abs(dy)-abs(dx),dy,dx) for dy in range(-REACH,REACH+1) for dx in range(-REACH,REACH+1)); return (best[2],best[3]) if best[0]>=.9*h1.sum() else None
def head_zone(cur,B1,role,at1=None):
    """本帧里 头+相连的头发/帽子/羽毛: 从头出发沿毛发色(role.hair)的不透明格走, 最远 role.hairlen 格"""
    h1=headmask(B1,role,at1); op=cur[...,3]>0; z=N.binary_dilation(h1,K3,iterations=4)&op; path=op&role.hair(cur) if role.hair else op&~ero(B1[...,3]>0,K3)
    for _ in range(role.hairlen):
        n=z|(N.binary_dilation(z,K3)&path)
        if n.sum()==z.sum(): break
        z=n
    return z
def steady(out,B,role,ats=None,NEAR=10,RES=2,ES=45,EN=32):
    r=[out[0].copy()]; log=[0]
    for j in range(1,len(out)):
        cur=out[j]; q=cur.copy(); C=np.where(cur[...,3:]>0,cur[...,:3],128).astype(int); op=cur[...,3]>0; G=static(B[j-1],B[j]); z=None
        if G:
            D_=np.stack([N.distance_transform_edt(~s) for _,_,s in G]); own=D_.argmin(0); dist=D_.min(0); be=np.full(op.shape,1e9); src=np.zeros_like(cur)
            for g,(dy,dx,s) in enumerate(G):
                for ry in range(-RES,RES+1):
                    for rx in range(-RES,RES+1):
                        p=shift(r[-1],dy+ry,dx+rx); P=np.where(p[...,3:]>0,p[...,:3],128).astype(int); e=N.uniform_filter(np.abs(P-C).max(-1).astype(float),5)+1.5*(abs(ry)+abs(rx))
                        if ry or rx: e=np.where(s,1e9,e)
                        u=(own==g)&(e<be); be[u]=e[u]; src[u]=p[u]
            st=np.any([s for _,_,s in G],0); mv=N.binary_dilation((B[j][...,3]>0)&~st,K3,iterations=2); ok=np.where(st,be<=ES,(be<=EN)&~mv)
            u=ok&op&(src[...,3]>0)&(dist<=NEAR)&(np.abs(src[...,:3].astype(int)-C).max(-1)<=TH)
            if role.rule:
                a0,a1=(ats[j-1],ats[j]) if ats else (None,None)
                if headmove(B[j-1],B[j],role,a0,a1)!=(0,0): z=head_zone(cur,B[j],role,a1); u&=~z
            q[u]=src[u]
        r.append(q); log.append(0 if z is None else int(z.sum()))
    return r,log
def hold(b0,Bb,cur,Bc,role,at0=None,at1=None):
    if np.array_equal(Bb,Bc): return b0.copy(),0
    G=static(Bb,Bc)
    if not G: return cur.copy(),-1
    st=np.any([s for *_,s in G],0); D_=np.stack([N.distance_transform_edt(~s) for *_,s in G]); own=D_.argmin(0); q=np.zeros_like(cur)
    for g,(dy,dx,_) in enumerate(G): u=own==g; q[u]=shift(b0,dy,dx)[u]
    ch=((Bc[...,3]>0)|(Bb[...,3]>0))&~st; ch=N.binary_opening(ch,K3); l,n=N.label(ch); ch=np.isin(l,[k+1 for k in range(n) if (l==k+1).sum()>=14]); new=N.binary_dilation(ch,K3,iterations=2) if ch.any() else ch
    zn=0
    if role.rule:
        if headmove(Bb,Bc,role,at0,at1)!=(0,0):                     # 旧头发整块擦掉再放本帧的, 免得留重影
            z=head_zone(cur,Bc,role,at1); zo=head_zone(b0,Bb,role,at0)
            for g,(dy,dx,_) in enumerate(G): w=(own==g)&shift(zo,dy,dx); q[w]=0
            hole=(q[...,3]==0)&(cur[...,3]>0); keep=N.binary_dilation(zo,K3,iterations=REACH); new=new|z|(hole&keep); zn=int(z.sum())
    q[new]=cur[new]; return clean(q,28)[0],zn if zn else int(new.sum())
# ---------- 落格 ----------
def cut(F,i,m): x,y=m['org'][str(i)]; return F[y:y+m['h'],x:x+m['w']]
def full7(q,i,m): F=np.zeros((700,700,4),np.uint8); x,y=m['org'][str(i)]; F[y:y+m['h'],x:x+m['w']]=q; return F
def retime(role,m,V,sp):
    """按画面内容重新对时: H3 有时整体越画越快, 姿势没漏, 只是早到. 逐帧与各素体比贴合, 在画面稳定处按顺序给每个姿势挑时刻(动态规划). 返回每个姿势的中心帧"""
    h,w,z=m['h'],m['w'],m['z']; B=[cut(role.body(i),i,m) for i,_,_ in sp]; Q=[]
    for v in V: M=np.median(v.reshape(h,z,w,z,3).transpose(0,2,1,3,4)[:,:,1:3,1:3].reshape(h,w,-1,3),2); Q.append(cutout(M))
    Q=np.stack(Q); mid=[(a+b)//2 for _,a,b in sp]; f=lambda t,j,dy,dx:float((np.roll(Q[t],(dy,dx),(0,1))&(B[j][...,3]>0)).sum()/(B[j][...,3]>0).sum())
    dy,dx=max((np.median([f(t,j,y,x) for j,t in enumerate(mid)]),-abs(y)-abs(x),y,x) for y in range(-5,6) for x in range(-6,7))[2:]
    dv=np.r_[0,[np.abs(V[t].astype(int)-V[t-1]).mean() for t in range(1,len(V))]]; ok=[t for t in range(2,len(V)-2) if dv[t:t+2].max()<3]; C={(t,j):f(t,j,dy,dx)-.0008*abs(t-mid[j]) if abs(t-mid[j])<=15 else -9 for t in ok for j in range(len(sp))}
    best={}; prev=[(0,-1,None)]*1; S=[{} for _ in sp]
    for j in range(len(sp)):
        run=(-99,None); k=0
        for t in ok:
            if j==0: S[j][t]=(C[t,j],None)
            else:
                while k<len(ok) and ok[k]<=t-4: run=max(run,(S[j-1][ok[k]][0],ok[k]),key=lambda q:q[0]); k+=1
                S[j][t]=(run[0]+C[t,j],run[1])
    t=max(S[-1],key=lambda q:S[-1][q][0]); o=[t]
    for j in range(len(sp)-1,0,-1): t=S[j][t][1]; o.append(t)
    return o[::-1]
def land(role,m,video):
    V=np.stack([f.to_ndarray(format='rgb24') for f in av.open(video).decode(video=0)]); w,h,z=m['w'],m['h'],m['z']; assert V.shape[1:3]==(h*z,w*z),V.shape; sp=m['spans'][m.get('first',2):m.get('first',2)+m['n']]; tc=retime(role,m,V,sp) if getattr(role,'retime',0) else [(a+b)//2 for _,a,b in sp]; role.tc=[(i,(a+b)//2,t) for (i,a,b),t in zip(sp,tc) if abs(t-(a+b)//2)>4]; Rw=[np.median(V[t-1:t+2],0) for t in tc]; ph=phase(np.stack(Rw),z); o=[]
    st=[float(np.abs(V[b-2].astype(int)-V[(a+b)//2]).mean()) for _,a,b in sp]; del V
    for r in Rw:
        r=np.roll(r,(-ph[1],-ph[2]),(0,1)); M=np.median(r.reshape(h,z,w,z,3).transpose(0,2,1,3,4)[:,:,1:3,1:3].reshape(h,w,-1,3),2); f=cutout(M); q,_=(getattr(role,'quant',None) or quant)([role.cal(M) if getattr(role,'cal',None) else M],[f],pal=role.pal); o.append(clean(q[0],28)[0])
    ids=[i for i,_,_ in sp]; B=[cut(role.body(i),i,m) for i in ids]
    best=max((round(float(np.median([cover(shift(q,dy,dx),b) for q,b in zip(o,B)])),3),-abs(dy)-abs(dx),dy,dx) for dy in range(-6,7) for dx in range(-12,13)); off=best[2:]; o=[shift(q,*off) for q in o]
    role.fit=off
    if getattr(role,'sole',0):      # 穿鞋角色: 上下按原版默认装鞋底对齐(素体光脚, 按贴合对齐会把人抬离地面), 左右按上半身贴合
        F=[bb(cut(role.ofull(i),i,m)[...,3]>0)[3] for i in ids]; dy=int(np.median([f-(bb(q[...,3]>0)[3]-off[0]) for f,q in zip(F,o)])); up=[]
        for b in B: u=b.copy(); g=bb(b[...,3]>0); u[int((g[1]+g[3])/2):]=0; up.append(u)
        dx=max((round(float(np.median([cover(shift(q,dy-off[0],x-off[1]),b) for q,b in zip(o,up)])),3),-abs(x),x) for x in range(-12,13))[2]; o=[shift(q,dy-off[0],dx-off[1]) for q in o]; off=(dy,dx)
    if role.eye:
        for j,i in enumerate(ids): o[j]=role.eye(o[j],np.roll(Rw[j],(-ph[1],-ph[2]),(0,1)),B[j],off,i,m)
    role.off=off; return ids,o,B,off,st
# ---------- 验收 ----------
def nearfar(role,q,i,m):
    """远腿应比近腿暗: 近-远亮度差. 远侧来自角色标注, 没有标注就不判"""
    F=role.far and role.far(i)
    if F is None or F is False: return None
    b=cut(role.body(i),i,m); g=legs(b)&(q[...,3]>0)&(role.legcol(q) if getattr(role,'legcol',None) else True); f=cut(F,i,m)&g; L=lum(q); a,c=ero(f),ero(g&~f); return round(float(L[c].mean()-L[a].mean()),1) if a.sum()>25 and c.sum()>25 else None
def isskin(q): C=q[...,:3].astype(int); return (q[...,3]>0)&(C[...,0]>195)&(C[...,0]-C[...,2]>22)&(C[...,1]<225)&(C[...,1]>120)
def hipskin(role,q,b,i,m):
    """胯部露肤格数: 有手工胯点(趴地等)用半径 10 格圆, 否则素体高 40~62%"""
    s=isskin(q)&(b[...,3]>0)
    if i in role.hips: X,Y=role.hips[i]; ox,oy=m['org'][str(i)]; yy,xx=np.mgrid[:q.shape[0],:q.shape[1]]; return int((s&(np.hypot(xx-X+ox,yy-Y+oy)<=10)).sum())
    ys,_=np.where(b[...,3]>0); y0,y1=ys.min(),ys.max(); s[:int(y0+(y1-y0)*.4)]=0; s[int(y0+(y1-y0)*.62):]=0; return int(s.sum())
def judge(role,o,B,ids,m,st):
    dy,dx=role.fit[0]-role.off[0],role.fit[1]-role.off[1]      # 贴合/错拍按最佳平移比形状, 与最终落位无关
    T=np.array([[cover(shift(q,dy,dx),b) for b in B] for q in o]); sim=np.array([[cover(a,b) for b in B] for a in B]); r=[]
    for j,i in enumerate(ids):
        c=T[j,j]; e=[]; cand=[n for n in range(len(ids)) if sim[n,j]<.93]
        if c<.95: e.append('贴合低')
        if cand:
            k=max(cand,key=lambda n:T[j,n])
            if T[j,k]>c+.01: e.append(f'错拍像{ids[k]}')
        nf=nearfar(role,o[j],i,m)
        if m['loop'] and nf is not None and nf<=-4: e.append('近远腿反')
        q,b=bb(o[j][...,3]>0),bb(B[j][...,3]>0); d=(b[1]-q[1],q[3]-b[3],b[0]-q[0],q[2]-b[2])
        if d[1]>9 or d[0]>role.__dict__.get('topmax',16): e.append('轮廓超出')
        if min(d)<-5: e.append('轮廓缺')
        hs=hipskin(role,o[j],B[j],i,m)
        if role.__dict__.get('modest') and hs>4: e.append(f'!胯部似肤色{hs},人工看')
        r.append(dict(帧=i,贴合=round(float(c),3),外扩=d,近远=nf,胯肤=hs,停留=round(st[j],2),毛病=e))
    return r
def finish(role,m,ids,o,B,ats=None):
    """跨帧处理 + 静止组. 返回 {帧:700画布成品}, {帧:原始}, 规则作用格数"""
    p,log=steady(o,B,role,ats); lg=dict(zip(ids,log)); p={i:full7(q,i,m) for i,q in zip(ids,p)}; raw={i:full7(q,i,m) for i,q in zip(ids,o)}
    for b,L in role.holds:
        if b in p:
            for i in L:
                if i not in raw: continue
                ys=slice(280,560); xs=slice(220,500); q,n=hold(p[b][ys,xs],role.body(b)[ys,xs],raw[i][ys,xs],role.body(i)[ys,xs],role,*(None if i_ not in HDL else (HDL[i_][1]-280,HDL[i_][0]-220) for i_ in(b,i))); F=np.zeros_like(p[b]); F[ys,xs]=q; p[i]=F; lg[i]=n
    return p,raw,lg
def view(role,m,ids,p,r,path):
    z=4; w,h=m['w'],m['h']; per=5; S=Image.new('RGB',(w*z*per,h*z*2*-(-len(ids)//per)),GB); d=ImageDraw.Draw(S)
    for j,i in enumerate(ids):
        X,Y=j%per*w*z,j//per*2*h*z; paste(S,cut(role.ofull(i),i,m),X,Y,z); paste(S,cut(p[i],i,m),X,Y+h*z,z); d.text((X+6,Y+4),str(i),fill=(255,255,0),font_size=34); d.text((X+6,Y+h*z+4),f"{r[j]['贴合']} {' '.join(r[j]['毛病'])}",fill=(255,90,90) if r[j]['毛病'] else (120,255,120),font=font(26))
    S.save(path)
def heads(role,ids,m): return [None if i not in HDL else (HDL[i][1]-m['org'][str(i)][1],HDL[i][0]-m['org'][str(i)][0]) for i in ids]
