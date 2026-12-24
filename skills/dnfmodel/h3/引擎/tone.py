"""1 倍图的明暗量法和把关. 线来自官方整身和默认装的待机首帧、玩家选中的图、没过的图"""
import numpy as np
from scipy import ndimage as N
W=np.array([.299,.587,.114]); K3=np.ones((3,3))
def measure(a):
    a=np.pad(np.asarray(a),((2,2),(2,2),(0,0))); m=a[...,3]>127; Y=a[...,:3].astype(float)@W; n=max(1,m.sum()); v=np.where(m,a[...,:3].astype(int)@[65536,256,1],-1); one=big=0
    for q in np.unique(v[m]):
        l,_=N.label(v==q); z=np.bincount(l.ravel())[1:]; one+=(z==1).sum(); big+=z[z>=12].sum()
    d=np.concatenate([np.abs(np.diff(Y,axis=0))[m[1:]&m[:-1]],np.abs(np.diff(Y,axis=1))[m[:,1:]&m[:,:-1]]])
    return {'浅色':(m&(Y>170)).sum()/n,'深色成片':N.binary_opening(m&(Y<95),K3).sum()/n,'大块平涂':big/n,'零散单格':one/n,'糊差':((d>0)&(d<24)).mean(),'近白':(m&(Y>225)).sum()/n,'最亮':float(np.percentile(Y[m],95))}
# ---------- 描边: 官方不用统一黑边, 边色跟着里面的材质走 ----------
边色={'白':(127,119,151),'肤':(183,103,87),'金':(151,95,55),'绿':(71,127,47),'蓝':(79,103,167),'红':(119,31,39),'紫':(135,87,143)}      # 浅材质的边, 5 位色
def _mat(c):
    import colorsys
    h,s,v=colorsys.rgb_to_hsv(*[x/255 for x in c]); h*=360; y=float(np.dot(c,W))
    if y<95: return None                                # 深材质自己就是深边, 不动
    if s<.17: return '白' if y>150 else None
    if (h<33 or h>345) and s<.45 and v>.8: return '肤'
    return '红' if h<20 or h>330 else '金' if h<70 else '绿' if h<170 else '蓝' if h<255 else '紫'
def _edges(a):
    """每个轮廓格 -> (y,x,里面的材质,里面的颜色,附近同色格数)"""
    from collections import Counter
    m=a[...,3]>127; q=np.pad(m,3); c=np.pad(a[...,:3].astype(int),((3,3),(3,3),(0,0))); ed=q&~N.binary_erosion(q); ins=q&~ed
    for y,x in zip(*np.where(ed)):
        nb=[tuple(c[y+j,x+i]) for j in range(-2,3) for i in range(-2,3) if ins[y+j,x+i]]
        if len(nb)<4: continue
        nb.sort(key=lambda k:-np.dot(k,W)); f=Counter(nb[:max(3,len(nb)//2)]).most_common(1)[0][0]; e=tuple(c[y,x]); near=sum(max(abs(e[i]-k[i]) for i in(0,1,2))<=16 for k in nb); yield y-3,x-3,_mat(f),f,e,near
def soft_edges(a):
    """把浅材质外圈过深的描边换成该材质自己的边色. 轮廓形状不动, 深色成片处不动. 返回 (图, 改了几格)"""
    a=np.asarray(a).copy(); n=0; o=a.copy()
    for y,x,k,f,e,near in _edges(a):
        if not k or near>=3: continue
        t=边色[k]
        if np.dot(e,W)<np.dot(t,W)-8: o[y,x,:3]=t; n+=1
    return o,n

# ---------- 把关: 硬线只拦真坏的, 其余都是提示. 样本和数字见 手册/01_定妆.md ----------
硬线={'孤点':.33,'零散单格':.48}      # 落格后碎成渣. 官方最高 .19/.46, 好图最高 .27/.38; 把好图随机打乱两成格子就会超
提示线={'大块平涂':dict(浅=.54,中=.54,深=.54),'细节':dict(浅=.68,中=.54,深=.42),'糊差':dict(浅=.25,中=.30,深=.36),'成片深色':dict(浅=.055),'近白':dict(浅=.10)}
下限=('细节','成片深色','近白')      # 这几项是低于线才提示, 其余是高于线
说法={'孤点':'落格后碎成渣：孤立的单格 {x:.0%}（线 {t:.0%}）','零散单格':'落格后碎成渣：散开的单格 {x:.0%}（线 {t:.0%}）','太素':'偏素：大块平涂 {大块平涂:.0%}，明暗和花纹的密度 {细节:.2f}（官方多在 54% 以下、{线:.2f} 以上），进游戏会显得简陋','糊差':'颜色过渡太软：相邻格分不开的占 {x:.1%}（超过 {t:.0%} 就提示，官方都没超过）','成片深色':'整块深色只有 {x:.1%}（官方浅色一般一成多），进游戏可能发糊','近白':'白得不够：接近纯白的只有 {x:.0%}（官方浅色最低 11%）'}
def kind(a): r=measure(a); m=a[...,3]>127; return '浅' if r['浅色']>.33 else '深' if (a[...,:3]@W<60)[m].mean()>.45 else '中'
def facts(a):
    """把关用的数. 成片深色=亮度 70 以下、连成 20 格以上的占比; 细节=明暗差 24 以上的邻格对数/人物格数"""
    a=np.asarray(a); r=measure(a); q=np.pad(a,((2,2),(2,2),(0,0))); m=q[...,3]>127; Y=q[...,:3].astype(float)@W; v=np.where(m,q[...,:3].astype(int)@[65536,256,1],-1); n=max(1,m.sum())
    same=np.any([np.roll(v,(y,x),(0,1))==v for y in(-1,0,1) for x in(-1,0,1) if y or x],0); l,k=N.label(m&(Y<70),K3); z=np.bincount(l.ravel())[1:]
    e=sum(((np.abs(np.diff(Y,axis=t))>24)&g).sum() for t,g in((0,m[1:]&m[:-1]),(1,m[:,1:]&m[:,:-1])))
    return {k_:r[k_] for k_ in('浅色','大块平涂','零散单格','糊差','近白')}|dict(孤点=float((m&~same).sum()/n),成片深色=float(z[z>=20].sum()/n),细节=float(e/n),色数=len(np.unique(v[m])))
def gate(a,k=None,back=False):
    """-> (类型, 数值, 硬线没过, 提示). 背面本来就花纹少, 样本又全是正面, 所以只查硬线和糊差"""
    k=k if k in('浅','中','深') else kind(a); r=facts(a); H=[说法[n].format(x=r[n],t=t) for n,t in 硬线.items() if r[n]>t]; over={n for n,d in 提示线.items() if k in d and (not back or n=='糊差') and (r[n]<d[k] if n in 下限 else r[n]>d[k])}
    I=[说法['太素'].format(线=提示线['细节'][k],**r)] if over&{'大块平涂','细节'} else []; return k,r,H,I+[说法[n].format(x=r[n],t=提示线[n][k]) for n in('糊差','成片深色','近白') if n in over]
def report(a,k=None,extra=(),back=False):
    k,r,H,I=gate(a,k,back); H=[*extra,*H]; return f'{k}色角色，'+('可以给玩家看' if not H else '建议重画：'+'；'.join(H))+(('。提示：'+'；'.join(I)) if I else '')
