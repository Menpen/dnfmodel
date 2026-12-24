"""把描好的肢体折线写成 原版修正.py(far 钩子).  用法: 写远侧.py 职业 折线.json [--附加 代码.py] [--粗 8.5,6]   已有的 原版修正.py 先备份到 工作区/补职业/<职业>/原版修正.旧N.py
折线.json: {"98":{"f":[[x,y],…],"n":…,"F":…,"N":…,"T":…}}  F/N=远/近侧手臂, f/n=远/近侧腿, T=躯干, 500 画布坐标(素体图.py --倍 7 上直接读). 看不见的不写
附加代码: 原样接在后面(body/ofull/doll 等钩子). 粗=远侧腿、远侧手臂离折线最远几格算; 写完用 远侧.py 职业 帧 --成品 看"""
from 共用 import *
模板='''"""%s: 循环段的远侧肢体. far(i)=远侧肢体蒙版(700 画布), 没标过返回 None"""
from ctx import *
yy,xx=np.mgrid[:700,:700]
def dist(P):
    d=np.full((700,700),1e9); P=[(x+100,y+100) for x,y in P]
    for (x0,y0),(x1,y1) in zip(P,P[1:]):
        L=(x1-x0)**2+(y1-y0)**2+1e-6; t=np.clip(((xx-x0)*(x1-x0)+(yy-y0)*(y1-y0))/L,0,1); d=np.minimum(d,np.hypot(xx-x0-t*(x1-x0),yy-y0-t*(y1-y0)))
    return d
# F/N=远/近侧手臂, f/n=远/近侧腿, T=躯干; 折线坐标是 500 画布, 照放大图点的
KL={%s}
def far(i):
    i=int(i)
    if i not in KL: return None
    m=B_(i)[...,3]>0; d={k:dist(v) for k,v in KL[i].items()}; o=np.zeros_like(m); In=dict(n=3.,N=2.2,T=3.6)
    for k in 'Ff':
        if k not in d: continue
        a=m&(d[k]<=(%s if k=='F' else %s))
        for n in 'nNT':
            if n in d: a&=(d[k]<d[n])&~(d[n]<=In[n])
        o|=a
    x,y=HD[i]; o&=np.hypot(xx-x,yy-y)>11; l,n=N.label(o); return np.isin(l,[k+1 for k in range(n) if (l==k+1).sum()>=12])
'''
def main(a):
    g=lambda k,d:a[a.index(k)+1] if k in a else d; f=ROOT/'职业库'/a[0]/'原版修正.py'; q=jload(Path(a[1])); leg,arm=g('--粗','8.5,6').split(',')
    K=',\n'.join(f'{i}:dict('+','.join(f'{k}={[tuple(p) for p in v]}'.replace(' ','') for k,v in d.items())+')' for i,d in q.items()); s=模板%(a[0],K,arm,leg)
    if g('--附加',None): s+=Path(g('--附加',None)).read_text('utf-8')
    if f.is_file() and f.read_text('utf-8')!=s:
        n=1
        while (WORK/'补职业'/a[0]/f'原版修正.旧{n}.py').exists(): n+=1
        o=WORK/'补职业'/a[0]/f'原版修正.旧{n}.py'; o.parent.mkdir(parents=True,exist_ok=True); o.write_text(f.read_text('utf-8'),'utf-8'); print('旧的存到',rel(o))
    f.write_text(s,'utf-8',newline='\n'); print('写好',rel(f),len(q),'帧')
if __name__=='__main__': main(sys.argv[1:])
