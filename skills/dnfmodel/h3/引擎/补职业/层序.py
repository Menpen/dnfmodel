"""核对叠层顺序.  用法: 层序.py 职业 [层A 层B]   不给层: 列出每两层互相盖住的格数(只有盖住很多的才值得看)
给两层(叠层顺序里的下标): 挑重叠最多的 6 帧, 上排=现在的顺序, 下排=把这两层对调, 自己看哪排对. 结果 层序_A_B.png"""
from 共用 import *
def main(a):
    import kitlink
    J=职业(a[0]); s=kitlink.source(J.J); L=J.J['叠层顺序']; n=len(L); A=[[None]*n for _ in range(J.N)]
    if len(a)<3:
        c=np.zeros((n,n),int)
        for i in range(J.N):
            m=[np.asarray(s.layer_world(l,i))[...,3]>127 for l in L]
            for x in range(n):
                for y in range(x+1,n): c[x,y]+=int((m[x]&m[y]).sum())
        for v,x,y in sorted(((int(c[x,y]),x,y) for x in range(n) for y in range(x+1,n)),reverse=True):
            if v>150 and x: print(f'{v:7d} 格  {x} {L[x]}  在下，{y} {L[y]}  在上')
        return
    x,y=int(a[1]),int(a[2]); q=[]
    for i in range(J.N): q.append((int(((np.asarray(s.layer_world(L[x],i))[...,3]>127)&(np.asarray(s.layer_world(L[y],i))[...,3]>127)).sum()),i))
    ids=sorted(i for _,i in sorted(q,reverse=True)[:6]); P=list(L); P[x],P[y]=P[y],P[x]
    def comp(o,i):
        w=Image.new('RGBA',(500,500)); [w.alpha_composite(s.layer_world(l,i)) for l in o]; return np.array(w)
    def cells(i): f=comp(L,i); g=comp(P,i); b=bb(f[...,3]>0); return [(f,b[0]-3,b[1]-3),(g,b[0]-3,b[1]-3)]
    w=max(bb(comp(L,i)[...,3]>0)[2]-bb(comp(L,i)[...,3]>0)[0] for i in ids)+6; print(格图(ids,cells,w,140,3,6,J.out/f'层序_{x}_{y}.png'))
if __name__=='__main__': main(sys.argv[1:])
