"""生成图的像素格. drawn: 是不是照像素画的(把关用); measure: 实际一格画成几像素(只作参考, 不再拿来淘汰).
要求 8 像素一格时, 图像模型常画成 4-5 像素, 落格照样好看, 所以不能按“格宽对不对”判. 只读图不改图"""
import numpy as np
from scipy import ndimage as N
直边线,偏细线,台阶线,平线=.42,.30,.49,.30      # 必过的 9 张: 直边最低 .43, 台阶最低 .60; 26 张新画和旧写法的好图台阶最低 .508. 平滑插画 123 张: 别的都够时台阶最高 .475; 台阶够的直边最高 .40, 平最低 .34
def _straight(Y,T):
    """每个硬边像素属于多长的一段笔直边(像素)"""
    o=[]
    for A in(Y,Y.T):
        d=np.abs(np.diff(A,axis=1)); p=np.pad(d,((0,0),(1,1))); e=(d>T)&(d>=p[:,:-2])&(d>=p[:,2:]); l=np.zeros(e.shape,int); r=np.zeros(e.shape,int)
        for y in range(len(e)): l[y]=np.where(e[y],(l[y-1] if y else 0)+1,0)
        for y in range(len(e)-1,-1,-1): r[y]=np.where(e[y],(r[y+1] if y+1<len(e) else 0)+1,0)
        o.append((l+r-1)[e])
    return np.concatenate(o)
def drawn(im):
    """是不是像素画 -> (合格, 偏细, 直边, 台阶).
    直边=硬边里连着 5 像素以上笔直的占比, 插画的斜线曲线低; 台阶=大色差在 1 像素内变完的占比, 糊图低; 平=人物里 3x3 像素内几乎没变化的占比, 插画高.
    偏细=是像素画, 但一格画得比要求的小: 直边不够而平也不高. 落格能用, 只提示"""
    a=np.asarray(im)[...,:3].astype(float); Y=a@np.array([.299,.587,.114]); s=[]
    for A in(Y,Y.T):
        d=np.abs(np.diff(A,axis=1)); t=np.abs(A[:,3:]-A[:,:-3]); k=t>40; s.append((np.maximum.reduce([d[:,:-2],d[:,1:-1],d[:,2:]])[k]/t[k]).clip(0,1))
    s=np.concatenate(s); r=[_straight(Y,T) for T in(24,60)]; bg=np.median(np.concatenate([a[:6].reshape(-1,3),a[:,:4].reshape(-1,3)]),0); fg=np.abs(a-bg).max(-1)>30
    if len(s)<200 or min(map(len,r))<200 or not fg.any(): return False,False,0.,0.
    x=float(np.mean([(q>=5).mean() for q in r])); y=float((s>.7).mean()); f=float((N.maximum_filter(Y,3)-N.minimum_filter(Y,3)<6)[fg].mean()); thin=x<直边线; return y>=台阶线 and (not thin or x>=偏细线 and f<=平线),thin,x,y
def runs(im,bg=None,T=30):
    """前景内相邻两条硬边的距离(亚像素: 过渡边按色差重心定位)"""
    a=np.asarray(im).astype(float)[...,:3]; bg=np.median(np.concatenate([a[:6].reshape(-1,3),a[:,:4].reshape(-1,3)]),0) if bg is None else bg; o=[]
    for g in(a,a.transpose(1,0,2)):
        fg=np.abs(g-bg).max(-1)>30
        for y in range(1,g.shape[0],3):
            if fg[y].sum()<8: continue
            d=np.abs(np.diff(g[y],axis=0)).max(-1); k=np.where(d>10)[0]
            if len(k)<2: continue
            c=np.split(k,np.where(np.diff(k)>1)[0]+1); e=np.array([(q*d[q]).sum()/d[q].sum() for q in c if d[q].sum()>T and len(q)<=5])
            for u,v in zip(e[:-1],e[1:]):
                if 2.2<v-u<60 and fg[y,int((u+v)/2+.5)]: o.append(v-u)
    return np.array(o)
def measure(im,lo=3.5,hi=20):
    """-> dict(格宽, 整齐度 0-1, 短段占比函数). 整齐度=游程落在整数格上的程度"""
    d=runs(im)
    if len(d)<200: return dict(格宽=None,整齐度=0,段数=len(d),d=d)
    P=np.arange(lo,hi+.01,.05); d1=d[d<=48]; s=np.array([np.cos(2*np.pi*d1[d1<=6.5*p]/p).mean()-1.5*(d1<.6*p).mean() for p in P]); ok=np.where(s>=s.max()-.06)[0]; i=ok[-1]; j=max(range(max(0,i-6),min(len(P),i+7)),key=lambda t:s[t])
    p=float(P[j]); return dict(格宽=round(p,2),整齐度=round(float(np.cos(2*np.pi*d1[d1<=6.5*p]/p).mean()),2),段数=len(d),d=d)
def short(r,cell): return float((r['d']<=.75*cell).mean()) if len(r['d']) else 0.
