"""看远侧肢体(循环段要染蓝的那只手和那条腿).  用法: 远侧.py 职业 9-24 [--阈 172] [--最小 45] [--成品]
不带 --成品: 按素体明暗猜(远侧画得暗). 带 --成品: 显示 原版修正.py 里 far() 的结果. 上排素体, 下排素体染蓝"""
import argparse
from 共用 import *
def 猜(b,阈=172,最小=45,头=.22):
    f=b[...,3]>0; L=b[...,:3].astype(float)@[.3,.59,.11]; m=f&(N.uniform_filter(np.where(f,L,0.),3)/np.maximum(N.uniform_filter(f*1.,3),.01)<阈); m=N.binary_opening(m,np.ones((3,3)))&f
    l,n=N.label(m); m=np.isin(l,[k+1 for k in range(n) if (l==k+1).sum()>=最小]); y=np.where(f)[0]; m[:int(y.min()+(y.max()-y.min())*头)]=0; return m
def 载入(J):
    import importlib.util,types
    f=J.f.parent/'原版修正.py'; src=f.read_text('utf-8').replace('from ctx import *',''); ns=dict(np=np,HD={int(k):v for k,v in J.J['头心'].items()},N=N,Image=Image,ImageDraw=ImageDraw,bb=bb,B_=lambda i:np.pad(J.素体(i),((100,100),(100,100),(0,0))),O_=lambda i:np.pad(J.原版(i),((100,100),(100,100),(0,0)))); exec(compile(src,str(f),'exec'),ns); return ns
def main():
    p=argparse.ArgumentParser(); p.add_argument('职业'); p.add_argument('帧'); p.add_argument('--阈',type=int,default=172); p.add_argument('--最小',type=int,default=45); p.add_argument('--头',type=float,default=.22); p.add_argument('--成品',action='store_true'); p.add_argument('--倍',type=int,default=4); p.add_argument('--每行',type=int,default=8); p.add_argument('--尺',type=int,default=10); p.add_argument('--名',default='远侧'); a=p.parse_args()
    J=职业(a.职业); ids=帧号(a.帧,J.N); ns=载入(J) if a.成品 else None; body=(lambda i:ns['body'](i)[100:600,100:600]) if ns and 'body' in ns else J.素体
    B=[bb(body(i)[...,3]>0) for i in ids]; w=max(b[2]-b[0] for b in B)+8; h=max(b[3]-b[1] for b in B)+8
    def cells(i):
        b=body(i); x,y=bb(b[...,3]>0)[:2]; x-=4; y-=4; r=b.copy(); m=ns['far'](i) if ns else 猜(b,a.阈,a.最小,a.头)
        if m is not None and m is not False:
            m=m[100:600,100:600] if ns else m; m=m&(b[...,3]>0); r[m,:3]=(r[m,:3]*[.3,.5,1.]).astype(np.uint8)
        return [(b,x,y),(r,x,y)]
    print(格图(ids,cells,w,h,a.倍,a.每行,J.out/f'{a.名}_{ids[0]:03d}.png',a.尺))
if __name__=='__main__': main()
