"""落格清理 clean2: RGBA 小人(1 倍像素) -> RGBA. 只依赖 numpy / scipy.
顺序: 1 按感知色距并色(同材质里挤在一起的色阶合并, 小面积点缀色不吃亏)
      2 保边合并(Potts/ICM): 每格可改成邻格的颜色, 代价=改色距离, 收益=少一条碎边. 差得远的(眼睛/宝石/镶边)代价大, 自然留住
      3 外轮廓不许变亮, 轮廓形状一格不动; 脸部方框内整块还原; 1 格宽的长线(褶线/镶边)不动
用法: from clean2 import clean2; b=clean2(a)            输入可以是 K 色减色后的图, 也可以是取样后没减色的图
      clean2(a, 强度=None, 色数=56, 保护=None, 保脸=True, 目标=.20)  强度 None=自动; 保护=同尺寸 bool, True 的格不动
"""
import numpy as np
from scipy import ndimage as N
K3=np.ones((3,3),int); NB=((0,1,1.),(0,-1,1.),(1,0,1.),(-1,0,1.),(1,1,.6),(1,-1,.6),(-1,1,.6),(-1,-1,.6))
def _lab(c):
    """sRGB -> OKLab*100, 色相两轴放大 2.2 倍: 白发和米色衣、米色和肤色明度相近, 不放大会并到一起"""
    c=np.asarray(c,float)/255; c=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
    l=np.cbrt(np.dot(c,np.array([[.4122214708,.2119034982,.0883024619],[.5363325363,.6806995451,.2817188376],[.0514459929,.1073969566,.6299787005]])))
    return np.dot(100*l,np.array([[.2104542553,1.9779984951,.0259040371],[.7936177850,-2.4285922050,.7827717662],[-.0040720468,.4505937099,-.8086757660]]))*[1,2.2,2.2]
def 找脸(a):
    """上部 32% 里最大的一片肤色 -> 外扩 1 格的方框. 背面或蒙面返回全 False"""
    m=a[...,3]>127; r=np.zeros(m.shape,bool)
    if not m.any(): return r
    ys=np.where(m.any(1))[0]; h=ys[-1]-ys[0]+1; C=a[...,:3].astype(int); R,G,B=C[...,0],C[...,1],C[...,2]
    s=m&(R>185)&(R-B>=20)&(R-B<120)&(R>=G+6)&(G>=B-6)&(G>125); s[ys[0]+int(.32*h):]=False; l,n=N.label(s,K3)
    if not n: return r
    z=np.bincount(l.ravel()); z[0]=0; k=z.argmax()
    if z[k]<18: return r
    y,x=np.where(l==k); r[max(0,y.min()-1):min(y.max(),y.min()+int(.15*h))+2,max(0,x.min()-1):x.max()+2]=True; return r&m
def 并色(a,色数=48,最小差=3.2,小色上限=40):
    """贪心两两合并: 先并色距<最小差的, 再并到 <=色数. 面积按上限封顶, 免得几格大的宝石色被吞"""
    m=a[...,3]>127; u,inv,n=np.unique((a[m][:,:3]//8*8+7),axis=0,return_inverse=True,return_counts=True); inv=inv.ravel(); L=_lab(u); rep=np.arange(len(u)); size=n.astype(float)
    if len(u)>160:       # 没减色的输入: 按面积从大到小, 色距<最小差 的归到已有的色上
        keep=[]
        for i in np.argsort(-size,kind='stable'):
            if keep:
                d=np.sqrt(((L[keep]-L[i])**2).sum(-1)); k=d.argmin()
                if d[k]<最小差: rep[i]=keep[k]; size[keep[k]]+=size[i]; continue
            keep.append(i)
    live=rep==np.arange(len(u)); D=np.sqrt(((L[:,None]-L[None])**2).sum(-1)); D[~live]=1e9; D[:,~live]=1e9; np.fill_diagonal(D,1e9)
    while True:
        s=np.minimum(size,小色上限); w=s[:,None]*s[None]/(s[:,None]+s[None]); c=D*D*w; near=D<最小差
        if near.any(): t=np.where(near,D,1e9)
        elif live.sum()>色数: t=np.where(D<1e8,c,1e18)
        else: break
        i,j=np.unravel_index(t.argmin(),t.shape)
        if size[i]<size[j]: i,j=j,i
        size[i]+=size[j]; live[j]=False; D[j]=1e9; D[:,j]=1e9; rep[rep==j]=i
    o=a.copy(); o[m,:3]=u[rep[inv]]; return o
def 合并(a,原=None,强度=1.,亮容=1.5,轮数=6,固定=None):
    """ICM. 能量 = min(色距,30)^2/σ² + 强度*Σ(邻格不同色)"""
    m=a[...,3]>127; H,Wd=m.shape; u,inv=np.unique(a[m][:,:3],axis=0,return_inverse=True); g=np.full((H+2,Wd+2),-1); g[1:-1,1:-1][m]=inv.ravel(); L=_lab(u); ref=_lab((a if 原 is None else 原)[...,:3]); edge=m&~N.binary_erosion(m); fix=np.zeros(m.shape,bool) if 固定 is None else 固定; pts=[p for p in zip(*np.where(m&~fix))]; S2=8.**2
    for r in range(轮数):
        ch=0
        for y,x in (pts if r%2==0 else pts[::-1]):
            nb=[(g[y+1+dy,x+1+dx],w) for dy,dx,w in NB]; me=g[y+1,x+1]; tot=sum(w for q,w in nb if q>=0); sc={}
            for q,w in nb:
                if q>=0: sc[q]=sc.get(q,0)+w
            if sc.get(me,0)>=.6*tot: continue
            best=(1e9,me)
            for q in {me,*sc}:
                if edge[y,x] and q!=me and L[q,0]>ref[y,x,0]+亮容: continue
                d=L[q]-ref[y,x]; e=min(float(d@d),900.)/S2+强度*(tot-sc.get(q,0))
                if e<best[0]-1e-9: best=(e,q)
            if best[1]!=me: g[y+1,x+1]=best[1]; ch+=1
        if not ch: break
    o=a.copy(); o[m,:3]=u[g[1:-1,1:-1][m]]; return o
def 找线(a,差=3.5,长=7):
    """1 格宽的褶线/镶边: 比左右(或上下)两侧都暗或都亮, 且连成 >=长 格. 这些格不动, 免得线被啃断"""
    m=a[...,3]>127; L=np.pad(np.where(m,_lab(a[...,:3])[...,0],np.nan),1,constant_values=np.nan); r=np.zeros(m.shape,bool)
    for sg in(1,-1):
        for dy,dx in((0,1),(1,0)):
            p,q=[sg*(L[1:-1,1:-1]-np.roll(L,(t*dy,t*dx),(0,1))[1:-1,1:-1]) for t in(1,-1)]; t=(p>差)&(q>差); l,n=N.label(t,K3); z=np.bincount(l.ravel()); z[0]=0; r|=z[l]>=长
    return r&m
def 单格率(a):
    """4 连通同色块只有 1 格的占比, 与 tone.py 的 零散单格 同口径"""
    a=np.pad(a,((1,1),(1,1),(0,0))); m=a[...,3]>127; v=np.where(m,a[...,:3].astype(int)@[65536,256,1],-1)
    return float((m&~np.any([np.roll(v,d,(0,1))==v for d in((0,1),(0,-1),(1,0),(-1,0))],0)).sum()/max(1,m.sum()))
def clean2(a,强度=None,色数=56,保护=None,保脸=True,最小差=2.4,目标=.20):
    """强度=None: 从轻到重试, 单格率 <=目标 就停(官方中位 .18, 小个 .20); 本来就达标的图只并色不合并. 给数字就按那个强度做一次"""
    a=np.asarray(a).copy(); m=a[...,3]>127; a[~m]=0; a[m,3]=255; a[m,:3]=a[m][:,:3]//8*8+7; fix=np.zeros(m.shape,bool) if 保护 is None else 保护&m
    if 保脸: fix|=找脸(a)
    b=并色(a,色数,最小差)
    if fix.any() and len(np.unique(a[m][:,:3],axis=0))>160: t=a.copy(); t[~fix]=0; a[fix]=并色(t,16,2.)[fix]      # 没减色的输入: 脸单独收到 16 色以内
    b[fix]=a[fix]; fix=fix|找线(b)
    if 强度 is not None: return 合并(b,a,强度,固定=fix)
    c=b
    for s in(.2,.35,.5,.75):
        if 单格率(c)<=目标: break
        c=合并(b,a,s,固定=fix)
    return c
if __name__=='__main__':
    import sys; from PIL import Image
    f,o=sys.argv[1:3]; Image.fromarray(clean2(np.array(Image.open(f).convert('RGBA')))).save(o)
