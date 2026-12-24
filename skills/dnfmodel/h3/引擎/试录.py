"""试录: 先录一两段看看像不像, 再铺开录. 一条命令出齐要看的: 每段对比图(上原版下试录, 左边定妆)、全部脸、一个动图, 再报几个数. 只读录像和落格, 不改选用"""
from ctx import *
import merge,landing,看图
def stat(a):
    """亮度, 鲜艳(最大色减最小色), 碎格%(上下左右没有一格和自己同色)"""
    m=a[...,3]>0; q=a[...,:3].astype(int); c=q[m]; same=sum((np.roll(q,d,(0,1))==q).all(-1) for d in((0,1),(1,0),(0,-1),(-1,0))); return np.array([(c@np.array([.299,.587,.114])).mean(),(c.max(1)-c.min(1)).mean(),100*(same[m]==0).mean()])
def gif(L,f):
    """左原版右试录, 每段循环两三遍. L=[(段名, {帧:试录}, 帧号)]"""
    z=2; old=看图.png(origin.frames(JOB)); H=[]; B=[bb(np.any([(old(i)[...,3]>0)|(P[i][...,3]>0) for i in I],0)) for _,P,I in L]; w=max(b[2]-b[0] for b in B)+8; h=max(b[3]-b[1] for b in B)+8
    for (k,P,I),b in zip(L,B):
        x,y=(b[0]+b[2])//2-w//2,b[3]+4-h
        for i in I*(3 if len(I)>5 else 4):
            S=Image.new('RGB',(w*z*2+4,h*z+24),看图.墙); d=ImageDraw.Draw(S); d.text((4,2),f'{k}　文件 {i:04d}　左原版 右试录',fill='white',font=看图.F1); [S.paste(看图.tile(q,(x,y,x+w,y+h),z,看图.底色['灰底']),(n*(w*z+4),24)) for n,q in enumerate((old(i),P[i]))]; H.append(S)
    f.parent.mkdir(parents=True,exist_ok=True); H[0].save(f,save_all=True,append_images=H[1:],duration=100,loop=0); print('  动图 '+f.as_posix())
def main(a):
    J=[x.split(':') for x in a if not x.startswith('--')]
    if not J or any(len(x)!=2 or not x[1].isdigit() for x in J): raise 人话(f'写上段号和种子：新工艺.cmd 试录 {NAME} 01:20261222 05:20261222（先 录制 这几段）')
    s0=np.mean([stat(sheet(t)) for t in('正面','背面') if sheet_file(t)],0); L=[]; print('定妆：亮度 %.0f　鲜艳 %.0f　碎格 %.0f%%'%tuple(s0))
    for no,s in J:
        k=seg(no); P={i:native(F) for i,F in merge.landed(no,s).items()}; I=[i for i in SEGS['分段'][k]['帧'] if i in P]; m=landing.task_of(no,s); r=np.median([stat(P[i]) for i in I],0); L.append((k,P,I)); edge=[]; sole=[]
        for i in I:
            x,y=(v-100 for v in m['org'][str(i)]); c=P[i][max(0,y):y+m['h'],max(0,x):x+m['w'],3]>0; e=''.join(n for n,q in(('左',c[:,0]),('右',c[:,-1]),('上',c[0]),('下',c[-1])) if q.any()); d=bb(P[i][...,3]>0)[3]-bb(rd(origin.frames(JOB)/f'{i:04d}.png')[...,3]>0)[3]
            if e: edge.append(f'{i:04d} {e}')
            if abs(d)>2: sole.append(f'{i:04d} {d:+d}')
        print(f'{k}：亮度 {r[0]:.0f}　鲜艳 {r[1]:.0f}　碎格 {r[2]:.0f}%'+(f'\n  碰到录像窗口的边，可能被切掉：{"、".join(edge)}' if edge else '')+(f'\n  最低点和原版差 3 格以上（+ 是更低）：{"、".join(sole)}' if sole else ''))
        q=[str(i) for i in I]+['--来源',f'{no}:{s}','--定妆']; 看图.main([*q,'--对原版']); 看图.main([*q,'--脸'])
    gif(L,看图.D/('试录_'+'+'.join(no for no,_ in J)+'.gif'))
