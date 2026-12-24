"""找素体(近乎)相同、只差平移的帧, 用来写 沿用.  用法: 找重复.py 职业 [最大差格数=60] [范围 119-139 时列出范围内全部两两结果]
差 = 对齐后素体轮廓不同的格数(按平移搜索 ±12) ; 衣服差 = 同一平移下默认装轮廓不同的格数"""
from 共用 import *
def main(a):
    J=职业(a[0]); lim=int(a[1]) if len(a)>1 else 60; only=set(帧号(a[2],J.N)) if len(a)>2 else None
    M=[J.素体(i)[...,3]>0 for i in range(J.N)]; B=[bb(m) for m in M]; O=[J.原版(i)[...,3]>0 for i in range(J.N)]
    for i in range(J.N):
        if only and i not in only: continue
        best=[]
        for j in range(i):
            if only and j not in only: continue
            if abs(int(M[i].sum())-int(M[j].sum()))>lim: continue
            dx0,dy0=B[i][0]-B[j][0],B[i][1]-B[j][1]; r=[]
            for px in {dx0,B[i][2]-B[j][2],0}:
                for py in {dy0,B[i][3]-B[j][3],0}:
                    for ex in(-1,0,1):
                        for ey in(-1,0,1):
                            q=np.roll(M[j],(py+ey,px+ex),(0,1)); r.append((int((q^M[i]).sum()),px+ex,py+ey))
            r=min(r)
            if r[0]<=lim: best.append((r[0],j,r[1],r[2],int((np.roll(O[j],(r[2],r[1]),(0,1))^O[i]).sum())))
        if best: print(i,'←',' '.join(f'{j}(差{d},移{x},{y},衣服差{o})' for d,j,x,y,o in sorted(best)[:4]))
if __name__=='__main__': main(sys.argv[1:])
