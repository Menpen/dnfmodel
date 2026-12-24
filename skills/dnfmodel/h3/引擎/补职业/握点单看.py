"""每个握点单独一格(两手离得远时 头心复查.py --握点 会切掉).  用法: 握点单看.py 职业 [帧] [--倍 3]   上素体 下带武器; 右手红 左手黄 估算蓝"""
from 共用 import *
def main(a):
    z=int(a[a.index('--倍')+1]) if '--倍' in a else 3; J=职业(a[0]); o=jload(J.out/'握点.json'); f=a[1] if len(a)>1 and not a[1].startswith('--') else ''; P=[(i,p) for i in 帧号(f,J.N) for p in o[str(i)]]; w=h=34; C={'右':(255,0,0),'左':(255,235,0)}
    print(rel(格图(list(range(len(P))),lambda k:[(q(P[k][0]),P[k][1][0]-w//2,P[k][1][1]-h//2) for q in (J.素体,J.带武器)],w,h,z,18,J.out/'握点_单看.png',点=lambda k,r:[(P[k][1][0],P[k][1][1],(0,120,255) if '估' in P[k][1][3:] else C[P[k][1][2]])],字=lambda k:f'= {P[k][0]}{P[k][1][2]}')))
if __name__=='__main__': main(sys.argv[1:])
