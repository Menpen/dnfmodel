"""总图.py 职业 [--帧 0-20] [--武器 rev] [--倍 3] [--每行 8] [--每页 24]
每格三行: 上=原版默认装, 中=带武器, 下=光身子. 用来起动作名、切分段、看朝向和左右腿."""
from 共用 import *
import argparse
a=argparse.ArgumentParser(); a.add_argument('职业'); a.add_argument('--帧'); a.add_argument('--武器'); a.add_argument('--倍',type=int,default=3); a.add_argument('--每行',type=int,default=8); a.add_argument('--每页',type=int,default=24); a.add_argument('--行',default='原版,武器,素体'); a.add_argument('--宽',type=int,default=0); a.add_argument('--名',default='总图'); q=a.parse_args()
J=职业(q.职业); ids=帧号(q.帧,J.N); 源=dict(原版=J.原版,武器=lambda i:J.带武器(i,q.武器),素体=J.素体)
B={i:bb(J.原版(i)[...,3]>0) for i in ids}
for n in range(0,len(ids),q.每页):
    g=ids[n:n+q.每页]; w=q.宽 or min(190,max(max(B[i][2]-B[i][0] for i in g)+16,90)); h=max(B[i][3]-B[i][1] for i in g)+14
    def c(i): x0,y0,x1,y1=B[i]; return [(源[t](i),(x0+x1)//2-w//2,y1+6-h) for t in q.行.split(',')]
    print(rel(格图(g,c,w,h,q.倍,q.每行,J.out/f'{q.名}_{g[0]:03d}-{g[-1]:03d}.png')))
