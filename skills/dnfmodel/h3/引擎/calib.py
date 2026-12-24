"""校色. H3 录出来整体偏暗约 10 级(灰底 128 变 118, 纯白变 240 上下), 直接按最近色收色, 白会掉到下一档, 浅色衣服就发灰.
每条录像开头约 9 帧就是定妆图本身: 先逐格对照解一份线性校正, 再按两边的颜色分布补一条平滑曲线, 把亮部找回来. 整条录像只用一份, 不会引入闪烁.
开关: 角色.json 落格 里 "校色":1 (新角色模板默认开; 没写就不校, 老角色结果不变). 角色钩子自己换过收色的, 这里自动让开.
另有只适合大色块平涂定妆的 归块、换大块、描边, 在 flat.py, 默认关"""
from ctx import *
import land,av,io,base64
ON=bool(CFG['落格'].get('校色',0)); FLAT=dict(CFG.get('亮部',{})) if ON else {}; VER=1
def own(): return land.quant is not land.QUANT0      # 角色自己的钩子换过收色, 不能再校一遍
def opening(video,m):
    """开头几帧合成一张 -> 每格一个颜色"""
    V=[]
    for f in av.open(str(video)).decode(video=0):
        V.append(f.to_ndarray(format='rgb24'))
        if len(V)>=7: break
    h,w,z=m['h'],m['w'],m['z']; r=np.median(np.stack(V[2:]),0); ph=land.phase(r[None],z); return np.median(np.roll(r,(-ph[1],-ph[2]),(0,1)).reshape(h,z,w,z,3).transpose(0,2,1,3,4)[:,:,1:3,1:3].reshape(h,w,-1,3),2)
def linear(X,T,bg):
    """稳健加权最小二乘, 每通道: 斜率, 平移, 随鲜艳度的修正. 不许串色, 否则鲜艳的颜色会被拉灰; 鲜艳的格子少, 加权"""
    X=np.r_[X,np.tile(bg,(200,1))]; T=np.r_[T,np.full((200,3),128.)]; w=np.ones(len(X)); C=np.zeros((3,3)); C[0]=1; C[1]=128-bg; ch=X.max(1)-X.min(1); lam=np.diag([2e4,1,2e4]); sat=1+3*(ch>70)
    for _ in range(12):
        for c in range(3): Q=np.c_[X[:,c],np.ones(len(X)),ch]; u=(w*sat)[:,None]; C[:,c]=np.linalg.solve((Q*u).T@Q+lam,(Q*u).T@T[:,c]+lam@[1,0,0])
        w=1/np.maximum(1,np.abs(put_on(X,C)-T).max(1)/8)
    return C
def put_on(M,C): return np.clip(M*C[0]+C[1]+(M.max(-1)-M.min(-1))[...,None]*C[2],0,255)
STEP=15.; GRID=np.arange(0,256,STEP)
def curve(a,b,bw=12.):
    """a 录像里的值, b 定妆的值, 同一张图的两份分布 -> 每 15 级加多少. 高斯平滑, 斜率限在 0.5 到 1.5 之间, 免得把一段颜色拉出色带"""
    q=np.linspace(2,98,49); x=np.percentile(a,q); d=np.percentile(b,q)-x; g=np.abs(GRID[:,None]-x[None]); w=np.exp(-.5*(g/bw)**2)+1e-9*np.exp(-g/20); s=(w@d)/w.sum(1); k=int(np.argmin(np.abs(GRID-np.median(x)))); L=STEP/2
    for i in range(k+1,len(s)): s[i]=np.clip(s[i],s[i-1]-L,s[i-1]+L)
    for i in range(k-1,-1,-1): s[i]=np.clip(s[i],s[i+1]-L,s[i+1]+L)
    return s
def refs(m):
    """录的时候给模型看的定妆图, 每格一个颜色. 新录像自己带着; 以前的去 任务 文件夹拿, 那里已经按别的窗口重画过的不能用"""
    z=m['z']
    for nm in ('A','back') if m.get('pic2') else ('A',):
        b=m.get('图',{}).get(nm); g=io.BytesIO(base64.b64decode(b)) if b else asset('任务',m[nm]); a=np.array(Image.open(g).convert('RGB'))[z//2::z,z//2::z].astype(float) if g else None
        if a is not None and a.shape[:2]==(m['h'],m['w']): yield a
def fit(video,m):
    """-> (校色函数, 说明). 录像开头对不上定妆时只按灰底平移"""
    M=opening(video,m); best=None
    for a in refs(m):      # 附背面图的录像, 开头站的可能是背面定妆: 两张都比, 用像的那张
        on=np.abs(a-128).max(-1)>0; r=min((float(np.abs(np.roll(M,(y,x),(0,1))-a)[on].mean()),y,x) for y in range(-6,7) for x in range(-8,9))
        if best is None or r[0]<best[0][0]: best=(r,a,on)
    bg=np.median(M[:4].reshape(-1,3),0)
    if best is None or best[0][0]>30: return (lambda X:np.clip(X+128-bg,0,255)),f'录像开头不像定妆图，只按灰底提亮 {np.mean(128-bg):.0f} 级'
    r,A,on=best; f=np.roll(land.cutout(M),r[1:],(0,1)); M=np.roll(M,r[1:],(0,1))
    same=on&(sum((np.roll(A,s,(0,1))==A).all(-1) for s in((0,1),(1,0),(0,-1),(-1,0)))>=2); C=linear(M[same],A[same],bg); L=put_on(M,C)      # 只用颜色成片的格子
    if not .94<f.sum()/on.sum()<1.06: f=on                    # 衣服和灰底太像被抠掉一块时, 改用定妆的轮廓来取
    S=[curve(L[f][:,c],A[on][:,c]) for c in range(3)]
    def cal(X): X=put_on(X,C); return np.clip(np.stack([X[...,c]+np.interp(X[...,c],GRID,S[c]) for c in range(3)],-1),0,255)
    e=lambda X:float(np.abs(X[same]-A[same]).mean()); return cal,f'和定妆的色差 {e(M):.0f} → {e(cal(M)):.0f}'
