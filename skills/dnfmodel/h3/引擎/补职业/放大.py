"""放大.py 职业 帧 [--倍 5] [--层 原版,素体,武器,只武器] [--每行 4] [--武器 rev]   带坐标线的大图, 点握点、描远侧肢体用. 读数是 500 画布坐标"""
from 共用 import *
import argparse
a=argparse.ArgumentParser(); a.add_argument('职业'); a.add_argument('帧'); a.add_argument('--倍',type=int,default=5); a.add_argument('--层',default='素体,武器'); a.add_argument('--每行',type=int,default=4); a.add_argument('--武器'); a.add_argument('--名',default='放大'); a.add_argument('--上半',type=int,default=0); q=a.parse_args(); J=职业(q.职业); ids=帧号(q.帧,J.N)
def 只武器(i):
    o=np.zeros((500,500,4),np.uint8)
    for l in J.武器(q.武器)['layers']:
        w=J.武器层(q.武器 or J.J['武器']['默认'],l,i); o=np.where(w[...,3:]>0,w,o)
    return o
源=dict(原版=J.原版,素体=J.素体,武器=lambda i:J.带武器(i,q.武器),只武器=只武器); B={i:bb((J.素体(i)[...,3]>0)|(只武器(i)[...,3]>0)) for i in ids}; w=max(b[2]-b[0] for b in B.values())+8; h=q.上半 or max(b[3]-b[1] for b in B.values())+8
print(rel(格图(ids,lambda i:[(源[t](i),(B[i][0]+B[i][2])//2-w//2,B[i][1]-4) for t in q.层.split(',')],w,h,q.倍,q.每行,J.out/f'{q.名}_{ids[0]:03d}.png',尺=10)))
