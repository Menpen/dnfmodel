"""修补工具箱(可选). 角色的 修补.py 按需调用; 引擎不会自动用. 坐标约定: 相对头心 HD[i] 的 (右,下), 700 画布.
规则: 补上去的像素只能取自本角色的帧或定妆图色板, 不许搬官方时装的零件."""
from ctx import *
sh=lambda a,dy,dx:np.roll(a,(dy,dx),(0,1)); op=lambda a:a[...,3]>0
def near(c,P=None): P=pal() if P is None else P; return P[np.abs(P-np.array(c)).sum(1).argmin()]
def poly(hd,pts):
    im=Image.new('1',(700,700)); ImageDraw.Draw(im).polygon([(hd[0]+a,hd[1]+b) for a,b in pts],fill=1); return np.array(im)
def holes(F,hd,x0,y0,x1,y1,c=(87,15,31)):
    a=F[...,3]>0; h=N.binary_fill_holes(a)&~a; w=np.zeros_like(h); w[hd[1]+y0:hd[1]+y1+1,hd[0]+x0:hd[0]+x1+1]=1; F[h&w]=[*c,255]
def snap(F):
    """收回到定妆图色板"""
    PAL=pal(); m=F[...,3]>0; q=F[m][:,:3].astype(int); F[m,:3]=PAL[((q[:,None]-PAL[None])**2).sum(2).argmin(1)]; F[~m]=0
def swap(P,i,j,src,dx,dy,clear,keep=(),fill=()):
    """i 帧的头换成 j 帧(同一套定妆、脸朝画面右)的头; clear=先擦的旧头, keep=不许擦也不许盖的手臂, fill=擦完露空要补的(多边形,色)"""
    S=P[j]; F=P[i]; k=np.zeros((700,700),bool)
    for q in keep: k|=poly(HD[i],q)&(F[...,3]>0)
    c=poly(HD[i],clear)&~k; F[c]=0
    for q,col in fill: f=poly(HD[i],q)&~k&(F[...,3]==0); F[f]=[*col,255]
    m=poly(HD[j],src)&(S[...,3]>0); ox,oy=HD[i][0]-HD[j][0]+dx,HD[i][1]-HD[j][1]+dy; yy,xx=np.where(m); ok=~k[yy+oy,xx+ox]; yy,xx=yy[ok],xx[ok]; F[yy+oy,xx+ox]=S[yy,xx]
    holes(F,HD[i],-14,0,14,12)
def bend(F,hd,pts,root,L,d,p):
    """多边形内像素按离根部远近位移, 腾空的格取最近的外部像素(空则空)"""
    if not any(d): return
    m=poly(hd,pts)&(F[...,3]>0); src=F.copy(); idx=N.distance_transform_edt(m,return_distances=False,return_indices=True); F[m]=src[idx[0],idx[1]][m]
    yy,xx=np.mgrid[:700,:700]; w=np.ones((700,700)) if root is None else np.clip(np.hypot(xx-hd[0]-root[0],yy-hd[1]-root[1])/L,0,1)**p
    sy,sx=(yy-np.rint(d[1]*w)).astype(int).clip(0,699),(xx-np.rint(d[0]*w)).astype(int).clip(0,699); g=m[sy,sx]; F[g]=src[sy,sx][g]
def seam(a,b,lo,hi):
    """在 lo..hi 行里找两张图最接得上的一行"""
    f=lambda y:float((np.abs(a[y-1:y+1].astype(int)-b[y-1:y+1]).sum(-1)*(op(a[y-1:y+1])|op(b[y-1:y+1]))).sum()); return min(range(lo,hi),key=f)
def shear(q,f):
    """逐行平移: f(y)=该行右移格数"""
    r=q.copy()
    for y in range(700):
        d=int(round(f(y)))
        if d: r[y]=np.roll(q[y],d,0)
    return r
def specks(F,n):
    """去掉不大于 n 格的孤立碎点(8 连通)"""
    l,k=N.label(op(F),np.ones((3,3))); c=np.bincount(l.ravel()); F[(c[l]<=n)&(l>0)]=0; return F
def swap_half(P,a,b):
    """一圈走路或跑步录得很好, 但左右腿整个差半圈: 前半圈和后半圈整帧对调, 不用重录. a、b 两半的帧号, 一样多. 先按头心对位, 再照原版轮廓微调 4 格以内"""
    L=[*a,*b]; S={i:P[i].copy() for i in L}
    for i,j in zip(L,[*b,*a]):
        o=O_(i)[...,3]>0; f=op(S[j]); dx,dy=HDV[i][0]-HDV[j][0],HDV[i][1]-HDV[j][1]; _,u,v=max((int((sh(f,dy+v,dx+u)&o).sum())-3*abs(u)-3*abs(v),u,v) for u in range(-4,5) for v in range(-4,5)); P[i]=sh(S[j],dy+v,dx+u)
def patch_holes(P,n):
    """衣服和灰底太像抠出来的小洞: 四周封住、不大于 n 格、原版那里也不透明的才补, 取周围偏暗的颜色. 返回 {帧:补了几格}"""
    K_=np.ones((3,3)); r={}
    for i in sorted(P):
        F=P[i]; a=op(F); l,k=N.label(N.binary_fill_holes(a,K_)&~a); o=O_(i)[...,3]>0; t=0
        for q in range(1,k+1):
            m=l==q; c=int(m.sum())
            if c>n or o[m].mean()<.5: continue
            v=F[...,:3].astype(int)[N.binary_dilation(m,K_)&~m&a]
            if not t: F=P[i]=F.copy()
            F[m]=[*near(v[np.argsort(v.sum(1))[len(v)//3]]),255]; t+=c
        if t: r[i]=t
    return r
def fit(S,F,m,h0,h1,r=6):
    """S 里 m 这块在 F 中的最佳平移 -> (差, 右移, 下移). 先按头心差估, 再在 r 格内找"""
    Y,X=np.where(m); a=S[Y,X].astype(int); a[a[:,3]==0]=128; bx,by=h1[0]-h0[0],h1[1]-h0[1]; best=None
    for v in range(by-r,by+r+1):
        for u in range(bx-r,bx+r+1):
            b=F[Y+v,X+u].astype(int); b[b[:,3]==0]=128; e=np.abs(a[:,:3]-b[:,:3]).sum(1).clip(0,240).mean()+.02*(abs(u-bx)+abs(v-by))
            if best is None or e<best[0]: best=(e,u,v)
    return best
头圈=[(-6,-22),(4,-24),(13,-20),(20,-8),(20,3),(14,9),(8,11),(-3,10),(-7,6),(-9,3),(-14,-2),(-14,-14)]      # 头和刘海, 不含垂下的头发. 相对头心, 脸朝画面右
def share(P,src,ids,pts=头圈,cls=None,lim=70):
    """站着、走着时脸和花纹逐帧在变: 几帧共用 src 帧里 pts 圈住的这一块(官方的走路也是一个头用到底). cls=只搬哪类颜色. 自动对位, 差得多(>lim)说明姿势不同, 不动"""
    if src not in P: return
    S=P[src].copy(); m=poly(HDV[src],pts)&op(S); m&=cls(S) if cls else True
    for i in ids:
        if i==src or i not in P: continue
        e,u,v=fit(S,P[i],m,HDV[src],HDV[i])
        if e>lim: print(f'    {i} 和 {src} 差太多，没共用'); continue
        F=P[i]=P[i].copy(); t,T=sh(m,v,u),sh(S,v,u)
        if cls: k=t&op(F)&(cls(F)|N.binary_dilation(cls(F))); F[k]=T[k]
        else: F[sh(poly(HDV[src],pts),v,u)&op(F)]=0; F[t]=T[t]
def lower(P,table,top=46,foot=9):
    """靴底比原版厚, 鞋底对齐会把整个人抬高, 手就离开武器: 上半身降回原位, 在裙摆到靴面之间抽掉同样行数(挑和下一行最像的), 脚底不动.
    table={帧:降几格}. top=头心往下多少格才开始抽(躲开上衣), foot=脚底往上留多少格不抽(靴面)"""
    for i,D in table.items():
        if i not in P or not D: continue
        F=P[i]; e=bb(op(F))[3]-foot; s=min(HD[i][1]+top,e-3*D); A=F.astype(int); A[A[...,3]==0]=0; c=[np.abs(A[r]-A[r+1]).sum() for r in range(s,e)]; n=len(c); INF=1e12; T=np.full((D+1,n+2),INF); T[0]=0; Z={}
        for k in range(1,D+1):      # 动态规划: 挑 D 行, 不许相邻, 总代价最小
            for j in range(n): a=T[k,j-1] if j else INF; q=T[k-1,j-2]+c[j] if j>=2 else (c[j] if k==1 else INF); T[k,j]=min(a,q); Z[k,j]=q<a
        k,j,cut=D,n-1,[]
        while k:
            if Z[k,j]: cut.append(s+j); j-=2; k-=1
            else: j-=1
        P[i]=np.concatenate([np.zeros((D,)+F.shape[1:],F.dtype),np.delete(F,cut,0)])
def eyes(P,table,upper,iris,skip=()):
    """补眼: 位置只认逐帧看过的 眼位表 {帧:[右,下]}, 睫毛 3 格在上一行, 瞳 2 格在本行. 表里没有=看不到眼睛, 不画. 必须照定妆图的眼位, 画完看全套脸部放大图"""
    for i,(dx,dy) in table.items():
        i=int(i)
        if i in skip or i not in P: continue
        x,y=HD[i]; q=P[i]=P[i].copy()
        for k in range(3):
            if q[y+dy-1,x+dx+k,3]: q[y+dy-1,x+dx+k,:3]=near(upper)
        for k in range(2):
            if q[y+dy,x+dx+k,3]: q[y+dy,x+dx+k,:3]=near(iris)
