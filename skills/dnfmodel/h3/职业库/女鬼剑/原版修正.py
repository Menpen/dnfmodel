"""女鬼剑: 按明暗分远近侧; 七帧手臂是速度拖影, 参考里换成一条实的手臂
坐标是看着放大的原版图手工标的. far(i)=远侧肢体蒙版(700 画布), 没标过返回 None"""
from ctx import *
def _manne(i):
    """素体 -> 紧身衣人偶: 近侧肢体浅灰, 远侧肢体深蓝, 头保留默认装(白发+脸). 给左右腿/手一个颜色线索"""
    b=B_(i); o=O_(i); r=np.zeros_like(b); f=b[...,3]>0; c=b[...,:3].astype(float); L=c@[.3,.59,.11]
    g=c[...,1]-c[...,2]; far=f&(N.uniform_filter(np.where(f,L,0.),3)/np.maximum(N.uniform_filter(f*1.,3),.01)<172); far=N.binary_opening(far,np.ones((3,3)))&f; l,n=N.label(far); far=np.isin(l,[k+1 for k in range(n) if (l==k+1).sum()>=45])
    v=np.clip(L/235,.2,1)[...,None]; r[...,:3]=np.where(far[...,None],v*[70,120,235],v*[235,235,225]).clip(0,255); r[...,3]=b[...,3]
    return r
def _doll(i,tint):
    o=O_(i).copy(); b=B_(i); f=b[...,3]>0; o[~N.binary_dilation(f,np.ones((3,3)),iterations=2)]=0
    if tint:
        far=(_manne(i)[...,2].astype(int)-_manne(i)[...,0]>60)&f; ys,xs=np.where(f); T=ys.min()+(ys.max()-ys.min())*.22; far[:int(T)]=False   # 头不染
        iy,ix=N.distance_transform_edt(~f,return_distances=False,return_indices=True); far=far[iy,ix]&(o[...,3]>0); C=o[...,:3].astype(float); sat=C.max(-1)-C.min(-1); hair=(C.min(-1)>120)&(sat<45)&~f; far&=~hair
        v=np.clip(C@[.3,.59,.11]/255*.6+.4,0,1)[...,None]; o[...,:3]=np.where(far[...,None],v*[60,110,255],C).astype(np.uint8)
    return o
# 原版这几帧的手臂是速度拖影, 参考里换成一条实的手臂(肩->手), 做法与旧补丁一致(画成伸出的袖子)
ARM={168:((367,428),(422,421)),170:((371,426),(408,394)),172:((370,434),(422,449)),65:((349,430),(320,447)),99:((420,401),(371,404)),114:((362,385),(396,389)),177:((388,437),(344,439))}
yy,xx=np.mgrid[:700,:700]
def band(i):
    (x0,y0),(x1,y1)=ARM[i]; L=np.hypot(x1-x0,y1-y0); t=((xx-x0)*(x1-x0)+(yy-y0)*(y1-y0))/L/L; d=np.abs((xx-x0)*(y1-y0)-(yy-y0)*(x1-x0))/L; return t,d,L
def fixarm(F,i,skin):
    if i not in ARM: return F
    F=F.copy(); t,d,L=band(i); k={99:.25,177:.35,65:.3,114:.05}.get(i,.12); F[(t>k)&(t<1.6)&(d<17)&~((t<.3)&(d>9))]=0
    if i in(168,170,172): F[(t>.17)&(t<1.6)&(d<24)&(xx>373)&(yy<452)]=0
    (x0,y0),(x1,y1)=ARM[i]; r=4.2-1.4*np.clip(t,0,1); a=(d<=r)&(t>=0)&(t<=1); e=a&(d>r-1.1); R=np.hypot(xx-x1,yy-y1); hand=R<=3.6; he=hand&(R>2.6)
    F[a]=[235,190,160,255] if skin else [58,56,64,255]; F[e]=[150,90,70,255] if skin else [22,20,26,255]; F[hand]=[240,205,180,255]; F[he]=[150,90,70,255]; return F
_B={}
def body(i):
    if i not in _B: _B[i]=fixarm(B_(i),i,True)
    return _B[i]
def far(i): q=_manne(i); return (q[...,2].astype(int)-q[...,0])>60
def doll(i,tint,coat=0): return fixarm(_doll(i,tint),i,False)
def bbx(i): return bb(body(i)[...,3]>0)
def orgs(ids,w,h,ml=8,mr=3,mt=3,mb=7):
    """相邻帧能放进同一窗口就用同一左上角, 放不下才换"""
    G=[];
    for i in ids:
        b=bbx(i)
        if G:
            u=G[-1][1]; v=(min(u[0],b[0]),min(u[1],b[1]),max(u[2],b[2]),max(u[3],b[3]))
            if v[2]-v[0]<=w-ml-mr and v[3]-v[1]<=h-mt-mb: G[-1][0].append(i); G[-1][1]=v; continue
        G.append([[i],b])
    r={}
    for g,(x0,y0,x1,y1) in G:
        ox=(x0+x1)//2-w//2-3 if x1-x0<w-16 else (x0+x1)//2-w//2; oy=y1+mb-h if y1-y0<=h-mt-mb else y0-(h-(y1-y0))//2
        for i in g: r[i]=(int(ox),int(oy))
    return r
_orgs=orgs
def orgs(ids,w,h):
    r=_orgs([i for i in ids],w,h) if ids!=[0] else {}
    if ids==[0]: b=bbx(0); r[0]=(int((b[0]+b[2])//2-w//2),int(b[3]+7-h))
    return r
