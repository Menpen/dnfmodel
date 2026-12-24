"""把标注好的分段、描述、沿用、时长写进 资料.json, 窗口按素体自动算, 写完自动检查.  用法: 写段.py 职业 段.json
段.json: {"段":{"01名":{"帧":[…],"循环":1,"背面图":1,"窗口":[w,h](可省),"描述":"英文"}},"沿用":{帧:[来源,dx,dy]},"沿用循环":{"125-136":[119,6]},"残影帧起笔":{},"静止组":[],"时长":{"0-3":160},"推测":[],"动作":[["动作名","小段名",起,止],…](可省)}"""
from 共用 import *
import 远侧,检查
def main(a):
    J=职业(a[0]); q=jload(Path(a[1])); D=J.J; ns=远侧.载入(J) if (J.f.parent/'原版修正.py').is_file() else {}; body=ns.get('body',lambda i:np.pad(J.素体(i),((100,100),(100,100),(0,0)))); up=lambda v:-(-v//8)*8
    D['分段']={}; D['动作描述']={}
    for k,s in q['段'].items():
        B=[bb(body(i)[...,3]>0) for i in s['帧']]; w,h=max(128,up(max(b[2]-b[0] for b in B)+17)),up(max(b[3]-b[1] for b in B)+15); h=max(h,144 if w>=152 else 160)
        e={'帧':s['帧']}; e.update({x:s[x] for x in('循环','背面图') if s.get(x)}); win=s.get('窗口') or [w,h]
        if win!=D['窗口']: e['窗口']=win
        D['分段'][k]=e; D['动作描述'][k]=s['描述']
    U={str(k):v for k,v in q.get('沿用',{}).items()}
    for r,(src,n) in q.get('沿用循环',{}).items():
        for j,i in enumerate(帧号(r,J.N)): U[str(i)]=[src+j%n,0,0]
    D['沿用']=dict(sorted(U.items(),key=lambda x:int(x[0])))
    for k in('残影帧起笔','静止组','胯点','看图头心','推测','原版人偶'):
        if k in q: D[k]=q[k]
    if '动作' in q: D['动作']=[dict(动作=x[0],小段=x[1],起=x[2],止=x[3],推测=True) for x in q['动作']]
    for r,ms in q.get('时长',{}).items():
        for i in 帧号(r,J.N): D['握点'][str(i)]['delay_ms']=ms
    J.存(); print('写好',rel(J.f)); 检查.check(职业(a[0]))
if __name__=='__main__': main(sys.argv[1:])
