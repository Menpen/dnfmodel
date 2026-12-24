"""头心.py 职业 猜            先按脸层和头顶猜每帧头心, 出对照图 头心_*.png (红圈=猜的位置, 半径 8 格)
头心.py 职业 点 文件.json     文件 {"帧或范围": [x,y]} (700 画布坐标 = 图上读数 + 100), 覆盖猜的
头心.py 职业 移 文件.json     文件 {"帧": [右移,下移]} 只写每种头的第一帧(图上没写“同N”的), 同一种头一起移. 只在 猜 之后用一次
头心.py 职业 看              只出图. 图上坐标线是 500 画布
头心.py 职业 写              写进 资料.json 的“头心”
头心 = 颅脸正中(不含头发、脖子). 同一个头的像素整块平移时自动沿用, 所以只需点每种头的一帧."""
from 共用 import *
J=职业(sys.argv[1]); 命令=sys.argv[2]; F=J.out/'头心.json'; r=8
yy,xx=np.mgrid[-r:r+1,-r:r+1]; 盘=np.hypot(yy,xx)<=r-.5
def 脸层():
    use_dnf(); from dnf_resources import read_npk; l=next((l for l in J.J['叠层顺序'] if l.startswith('face/')),None)
    if not l: return [None]*J.N      # 默认装没有脸层(男鬼剑、弓箭手、暗夜使者), 只按头顶猜
    g=game(); p=f"sprite_character_{J.J['class']}_{J.J['equipment']}_avatar_face.NPK"
    return origin._raw(next(x for x in read_npk(g/p) if x['path'].endswith('/avatar/'+l+'.img')),g)
def 取(i,x,y): b=J.素体(i); return b[y-r:y+r+1,x-r:x+r+1]
def 找(i,T,c,R=14):
    """在 i 帧 c 附近找和模板 T 逐格相同最多的位置"""
    b=J.素体(i); m=盘&(T[...,3]>0); best=(0,None)
    for y in range(max(r,c[1]-R),min(499-r,c[1]+R)+1):
        for x in range(max(r,c[0]-R),min(499-r,c[0]+R)+1):
            q=b[y-r:y+r+1,x-r:x+r+1]; s=float(((q==T).all(-1)&m).sum()/m.sum())
            if s>best[0]: best=(s,(x,y))
    return best
def 猜():
    f=脸层(); o={}; T=[]
    for i in range(J.N):
        b=J.素体(i)[...,3]>0; ys,xs=np.where(b); t=ys.min(); c0=(int(np.median(xs[ys<t+4])),int(t+8)); c=c0; 来='头顶'
        if f[i] is not None and f[i][2][...,3].any(): x,y,a=f[i]; q=bb(a[...,3]>0); c=(round(x+(q[0]+q[2])/2)-2,round(y+(q[1]+q[3])/2)-3); 来='脸层'
        hit=max(((*找(i,t_,c),j) for j,t_,_ in T),default=(0,None,None),key=lambda v:v[0])
        if hit[0]>=.8: c=hit[1]; 来=f'同{hit[2]}'
        else: T.append((i,取(i,*c),c))
        o[str(i)]=[c[0]+100,c[1]+100,来]
    return o
def 点(f):
    o=jload(F); new={i:v for k,v in jload(f).items() for i in 帧号(k,J.N)}
    for i,v in new.items(): o[str(i)]=[v[0],v[1],'点']
    for i in range(J.N):      # 沿用点过的
        s=o[str(i)]
        if s[2]=='点': continue
        k=s[2][1:]
        if s[2].startswith('同') and o.get(k,[0,0,''])[2]=='点':      # 猜的时候和某帧同一个(点错的)东西, 那帧点过了就在它附近找头
            c=(o[k][0]-100,o[k][1]-100); h=找(i,取(int(k),*c),c,24)
            if h[0]>=.7: o[str(i)]=[h[1][0]+100,h[1][1]+100,'同'+k]; continue
        hit=max(((*找(i,取(j,o[str(j)][0]-100,o[str(j)][1]-100),(s[0]-100,s[1]-100)),j) for j in range(J.N) if o[str(j)][2]=='点'),default=(0,None,None),key=lambda v:v[0])
        if hit[0]>=.8: o[str(i)]=[hit[1][0]+100,hit[1][1]+100,f'同{hit[2]}']
    return o
def 看(o):
    ids=list(range(J.N)); n=60; 名=lambda i:o[str(i)][2]
    for k in range(0,J.N,n): g=ids[k:k+n]; print(rel(格图(g,lambda i:[(q,o[str(i)][0]-100-20,o[str(i)][1]-100-20) for q in(J.素体(i),J.原版(i))],40,40,4,12,J.out/f'头心_{g[0]:03d}.png',尺=10,点=lambda i,r_:[(o[str(i)][0]-100,o[str(i)][1]-100,(255,0,0) if r_ else (0,200,0))],字=名)))
if 命令=='猜': o=猜(); jsave(F,o,None); 看(o); print('不同的头',[i for i,v in o.items() if not v[2].startswith('同')])
if 命令=='点': o=点(sys.argv[3]); jsave(F,o,None); 看(o)
if 命令=='移':
    o=jload(F); m=jload(sys.argv[3])
    for i,v in o.items():
        d=m.get(v[2][1:] if v[2].startswith('同') else i)
        if d: v[0]+=d[0]; v[1]+=d[1]
    jsave(F,o,None); 看(o)
if 命令=='看': 看(jload(F))
if 命令=='写': o=jload(F); J.J['头心']={k:v[:2] for k,v in o.items()}; J.存(); print('写入头心',len(o))
