"""查帧: 扫全套帧, 把可疑的列出来, 拼成图. 只查机器认得准的几类:
  细缝    身子里面 2–14 格的小洞(衣服和腿、手臂之间没接上)
  碎块    和人物断开的碎点、碎块(飘带断了一截、录像里的渣)
  手偏    手不在握点上: 握点处不像手的颜色, 轮廓挪几格才对得上原版, 两条都中才报
  突变    从上一帧到这一帧, 新版变得比原版多得多(披风翻面、辫子换边、补过的手接不上)
落格报告(贴合、近远腿、轮廓)、握点检查、审图 已经查的不在这里重复.
试过又去掉的, 误报太多: 灰点(正常花纹就有几百处)、头的大小(头发一甩就变宽)、多出来的手脚(报出来的全是飘带和裙摆). 这三样用 看 命令自己看"""
from ctx import *
import re,看图
K3=np.ones((3,3),bool); 类=('细缝','碎块','手偏','突变'); 半=22; 一类最多=20
def around(i): c=next((c for c in JOB['动作'] if c['起']<=i<=c['止']),None); return (c['起'],c['止']) if c else (i,i)
def pieces(m,lo):
    """-> [(格数, 掩码)] 8 连通"""
    l,n=N.label(m,K3); z=np.bincount(l.ravel()); return [(int(z[k]),l==k) for k in range(1,n+1) if z[k]>=lo]
def mid(g): ys,xs=np.where(g); return int(xs.mean()),int(ys.mean())
def gaps(b,s):
    """s=原版光身子收一格: 洞落在身子里面才算, 手臂和腰之间本来就有的空当不算"""
    o=[]; l,n=N.label(N.binary_fill_holes(b)&~b)
    for k,c in enumerate(N.find_objects(l),1):
        g=l[c]==k; z=int(g.sum())
        if 2<=z<=14 and N.distance_transform_edt(np.pad(g,1)).max()<=1.5 and s[c][g].mean()>=.6: ys,xs=np.where(g); o.append((int(xs.mean())+c[1].start,int(ys.mean())+c[0].start,z,f'{z} 格'))
    return o
def loose(b): return [(*mid(g),z,f'{z} 格') for z,g in sorted(pieces(b,1),key=lambda t:-t[0])[1:]]
def hands(Q,old):
    """手是什么颜色从全套握点自己学, 不用填"""
    P=pal(); k=len(P); I={}; at=np.zeros(k+1); al=np.zeros(k+1); yy,xx=np.mgrid[-4:5,-4:5]; disc=yy**2+xx**2<=18
    for i,q in Q.items():
        m=q[...,3]>0; u,v=np.unique(q[m][:,:3].astype(int),axis=0,return_inverse=True); I[i]=np.zeros(m.shape,int); I[i][m]=1+np.abs(u[:,None]-P[None]).sum(-1).argmin(1)[v.ravel()]; al+=np.bincount(I[i].ravel(),minlength=k+1)
        for x,y in 看图.grips(i): x,y=int(x),int(y); at+=np.bincount(I[i][y-4:y+5,x-4:x+5][disc],minlength=k+1)
    if at.sum()==0: return {}
    w=np.r_[-1.,np.clip(np.log((at[1:]/at[1:].sum()+.004)/(al[1:]/al[1:].sum()+.004)),-1.5,1.5)]; r=9; R={}
    for i in Q:
        for x,y in 看图.grips(i):
            x,y=int(x),int(y); T=old(i)[y-r:y+r+1,x-r:x+r+1,3]>0; B=np.pad(Q[i][...,3]>0,20); s=float(w[I[i][y-4:y+5,x-4:x+5][disc]].mean())
            if not .08<T.mean()<.92 or s>=-.2: continue
            f=lambda dx,dy:(lambda W:float((T&W).sum()/max(1,(T|W).sum())))(B[20+y+dy-r:21+y+dy+r,20+x+dx-r:21+x+dx+r]); v,dx,dy=max((f(a,b)-.006*(abs(a)+abs(b)),a,b) for a in range(-9,10) for b in range(-9,10))
            if v-f(0,0)>.14 and max(abs(dx),abs(dy))>=3: R.setdefault(i,[]).append((x,y,max(abs(dx),abs(dy)),f'手比握点偏右 {dx} 偏下 {dy}'))
    return R
def moved(a,b,R=4):
    """b 的每一小块在 a 的附近(±R 格)找最像的, 还差多少 -> 差值图, 平均"""
    x0,y0,x1,y1=bb((a[...,3]>0)|(b[...,3]>0)); s=(slice(max(0,y0-6),y1+6),slice(max(0,x0-6),x1+6)); g=lambda q:np.where(q[s][...,3]>0,q[s][...,:3]@np.array([.299,.587,.114],np.float32),128).astype(np.float32); A,B=g(a),g(b); m=N.binary_erosion(b[s][...,3]>0); e=np.full(A.shape,1e9,np.float32)
    for dy in range(-R,R+1):
        for dx in range(-R,R+1): e=np.minimum(e,N.uniform_filter(np.abs(np.roll(A,(dy,dx),(0,1))-B),5))
    e=e*m; v=N.uniform_filter(e,13); y,x=np.unravel_index(v.argmax(),v.shape); return float(e[m].mean()),(int(x)+s[1].start,int(y)+s[0].start)
def jumps(Q,old):
    """新版的变化量和原版的比, 和自己全套的平常水平比"""
    r={i:(moved(Q[i],Q[i+1]),moved(old(i),old(i+1))[0]) for i in Q if i+1 in Q and i<around(i)[1]}
    if len(r)<20: print('  突变：帧太少，比不出平常水平，这一类没查'); return {}
    t={i:float(np.log((n[0]+1.5)/(o+1.5))) for i,(n,o) in r.items()}; c=float(np.median(list(t.values()))); d=1.48*float(np.median([abs(v-c) for v in t.values()]))+1e-6
    return {i+1:[(*r[i][0][1],round((v-c)/d,1),f'比上一帧多变 {np.exp(v-c):.1f} 倍')] for i,v in t.items() if (v-c)/d>=2.5}
def scan(Q,only=类):
    old={i:rd(origin.frames(JOB)/f'{i:04d}.png') for i in Q}.get; A={i:q[...,3]>0 for i,q in Q.items()}; o={k:{} for k in only}
    for i in Q:
        s=B_(i)[100:600,100:600,3]>0
        for k,f in(('细缝',lambda:gaps(A[i],N.binary_erosion(s,K3))),('碎块',lambda:loose(A[i]))):
            if k in only: o[k][i]=f()
    if '手偏' in only: o['手偏']=hands(Q,old)
    if '突变' in only: o['突变']=jumps(Q,old)
    return o
def merge_same(R):
    """连着几帧同一个地方只算一处 -> [(首帧, 末帧, x, y, 大小, 说明)]"""
    o=[]
    for i in sorted(R):
        for x,y,z,t in R[i]:
            u=(x-HDV[i][0],y-HDV[i][1]); g=next((g for g in o if g[1]==i-1 and around(i)[0]<=g[1] and max(abs(u[0]-g[6][0]),abs(u[1]-g[6][1]))<=3),None)
            if g: g[1]=i; g[6]=u
            else: o.append([i,i,x,y,z,t,u])
    return [g[:6] for g in o]
def main(a):
    a=list(a); only=看图.take(a,'--只'); me=(看图.take(a,'--来源',1) or ['成品'])[0]; only=[x for t in only or [] for x in re.split('[,，、]',t) if x] or list(类); bad=[x for x in a if x.startswith('--')]+[x for x in only if x not in 类]
    if bad: raise 人话(f'没有“{bad[0]}”。写法：查帧 {NAME} [帧号…] [--只 {"、".join(类)}] [--来源 落格]')
    ids,name=看图.pick(a); t,f=看图.src(me,range(NF)); Q={i:q for i in range(NF) for q in [f(i)] if q is not None and q[...,3].any()}; ids=set(ids)&set(Q)      # 总是扫全套: 手的颜色、平常变多少 都要从全套里学, 只是挑要看的报
    if not ids: raise 人话(f'这几帧还没有图。先运行：新工艺.cmd 合成 {NAME}（只想查没修补的：加 --来源 落格）')
    F=scan(Q,only); T=[]; old=看图.png(origin.frames(JOB)); print(f'{NAME}：查了 {len(ids)} 帧（{t}）。方括号 = 离头心 [右,下]，写 --框 和 修补.json 用的就是它')
    for k in only:
        G=[g for g in merge_same(F[k]) if ids&set(range(g[0],g[1]+1))]
        if k in('手偏','突变'): G.sort(key=lambda g:-g[4])
        print(f'  {k} {len(G)} 处'+('：'+'　'.join(f'{b:04d}'+(f'-{e:04d}' if e>b else '')+f' [{x+100-HDV[b][0]},{y+100-HDV[b][1]}] {s}' for b,e,x,y,_,s in G[:一类最多]) if G else '')+(f'　…还有 {len(G)-一类最多} 处没列' if len(G)>一类最多 else ''))
        for b,e,x,y,_,s in G[:一类最多]:
            def draw(b=b,x=x,y=y,c=看图.底色['绿底' if k in('细缝','碎块') else '灰底']):
                lo,hi=around(b); return [False if q is None else 看图.tile(q,(x-半,y-半,x+半,y+半),4,c,(x,y)) for q in(Q.get(b-1) if lo<b else None,Q[b],Q.get(b+1) if b<hi else None,old(b))]
            T.append((f'{k} {b:04d}'+(f'-{e:04d}' if e>b else ''),(2*半,2*半),draw))
    if not T: print('  没有可疑的'); return []
    print('  图从上到下：前一帧、这一帧、后一帧、原版；四边红线指着可疑的地方。只是可疑，衣服之间本来的空当不用修'); return 看图.put_pages(f'查帧_{t}_{name}'+('' if len(only)==len(类) else '_'+'+'.join(only)),f'{NAME}　查帧（{t}）　从上到下：前一帧、这一帧、后一帧、原版',T,['前','这帧','后','原版'],4)
