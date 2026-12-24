"""只有光身子的坐标图, 点头心、描远侧肢体用(比 放大.py 紧凑, 不受武器大小影响).  用法: 素体图.py 职业 帧 [--倍 4] [--每行 6] [--名 素体] [--层 素体|原版|武器]   读数是 500 画布"""
from 共用 import *
import argparse
def main():
    a=argparse.ArgumentParser(); a.add_argument('职业'); a.add_argument('帧'); a.add_argument('--倍',type=int,default=4); a.add_argument('--每行',type=int,default=6); a.add_argument('--名',default='素体'); a.add_argument('--层',default='素体'); q=a.parse_args(); J=职业(q.职业); ids=帧号(q.帧,J.N); F=dict(素体=J.素体,原版=J.原版,武器=J.带武器)
    B={i:bb(J.素体(i)[...,3]>0) for i in ids}; w=max(b[2]-b[0] for b in B.values())+8; h=max(b[3]-b[1] for b in B.values())+8
    print(rel(格图(ids,lambda i:[(F[l](i),(B[i][0]+B[i][2])//2-w//2,B[i][1]-4) for l in q.层.split(',')],w,h,q.倍,q.每行,J.out/f'{q.名}_{ids[0]:03d}.png',尺=10)))
if __name__=='__main__': main()
