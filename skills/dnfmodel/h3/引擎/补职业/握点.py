"""握点.py 职业 猜 [--武器 knuckle] [--收腕 0]   从武器像素猜握点(适合拳套、指虎这种套在手上的武器), 出图 握点_*.png
握点.py 职业 猜柄 [--暗 80]     刀剑、匕首: 用武器里的暗色柄(护手到柄尾的正中)猜一个右手握点, 贴到最近的素体格; 必须看图改
握点.py 职业 猜弓              弓、弩: 用弓把的浅色缠带(没有就用两弓梢的正中)猜一个左手握点, 贴到最近的素体格, 离得远标“估”; 必须看图改
握点.py 职业 猜双              匕首、双剑: 按护手的橙色猜最多两个握点(画面左=右手, 画面右=左手, 背身和交叉时要改)
握点.py 职业 点 文件.json      文件 {"帧或范围": 点} 或 {"帧": {"来自": 帧}}(手部像素相同的帧, 按头心位移照搬)
      或 {"帧或范围": {"无":"原因"}}: 图上有武器但不在手里(脚踩、背着、飞出去), 检查时不再报缺握点
      点 = [[x,y,"右"],[x,y,"左","估"]] 或 [] (手里没武器). 500 画布坐标, 直接读图上的线. "估"=手被挡住, 是估算
握点.py 职业 看 [--帧 0-20] [--武器 rev]
握点.py 职业 写                写进 资料.json 的“握点”
手: 右=人物自己的右手. 图上: 红圈=右 黄圈=左 蓝圈=估算."""
from 共用 import *
import argparse
a=argparse.ArgumentParser(); a.add_argument('职业'); a.add_argument('命令'); a.add_argument('文件',nargs='?'); a.add_argument('--暗',type=int,default=80); a.add_argument('--武器'); a.add_argument('--帧'); a.add_argument('--收腕',type=float,default=0); a.add_argument('--每行',type=int,default=8); a.add_argument('--倍',type=int,default=3); a.add_argument('--每页',type=int,default=24); q=a.parse_args(); J=职业(q.职业); F=J.out/'握点.json'; NF=J.out/'握点_无.json'
def 猜():
    k=q.武器 or J.J['武器']['默认']; o={}
    for i in range(J.N):
        P=[]
        for l in J.武器(k)['layers']:
            m=J.武器层(k,l,i)[...,3]>127; L,n=N.label(m,np.ones((3,3)))
            for j in range(1,n+1):
                c=L==j
                if c.sum()<14: continue
                y,x=np.where(c); P.append([int(c.sum()),float(x.mean()),float(y.mean()),l[-1]])
        P.sort(reverse=True); r=[]
        for s,x,y,l in P:
            if all(np.hypot(x-u[0],y-u[1])>5 for u in r): r.append([round(x),round(y),'?'+l])
        o[str(i)]=r[:2]
    return o
def 猜柄():
    o={}; yy,xx=np.mgrid[:500,:500]
    for i in range(J.N):
        m=np.zeros((500,500),bool); W=J.武器(q.武器)
        for l in W['layers']+([W['middle_layer']] if W.get('middle_layer') else []): w=J.武器层(W['kind'],l,i); m|=(w[...,3]>127)&(w[...,:3].max(-1)<q.暗)
        L,n=N.label(N.binary_dilation(m,np.ones((3,3)),iterations=4)); z=[(m&(L==k)).sum() for k in range(1,n+1)]
        if not z or max(z)<4: o[str(i)]=[]; continue
        y,x=np.where(m&(L==1+int(np.argmax(z)))); c=((x.min()+x.max())/2,(y.min()+y.max())/2); b=J.素体(i)[...,3]>0; d=np.where(N.binary_erosion(b,iterations=2),np.hypot(xx-c[0],yy-c[1]),1e9); u=int(d.argmin()); o[str(i)]=[[u%500,u//500,'右']]
    return o
def 猜弓():
    o={}; yy,xx=np.mgrid[:500,:500]
    for i in range(J.N):
        W=J.武器(q.武器); w=np.zeros((500,500,4),np.uint8)
        for l in W['layers']: a=J.武器层(W['kind'],l,i); w[a[...,3]>127]=a[a[...,3]>127]
        m=N.binary_opening(w[...,3]>0,np.ones((2,2)))
        if m.sum()<30: o[str(i)]=[]; continue
        P=np.argwhere(m)[:,::-1].astype(float); c=P.mean(0); A=P[np.hypot(*(P-c).T).argmax()]; B=P[np.hypot(*(P-A).T).argmax()]; u=(B-A)/np.hypot(*(B-A)); t=(P-(A+B)/2)@u; 半=np.hypot(*(B-A))/2; v=w[...,:3][P[:,1].astype(int),P[:,0].astype(int)].astype(int); 白=(v.min(1)>150)&(abs(t)<半*.35)
        c=(P[白].min(0)+P[白].max(0))/2 if 白.sum()>=4 else P[abs(t)<=np.sort(abs(t))[min(12,len(t)-1)]].mean(0)
        d=np.where(N.binary_erosion(J.素体(i)[...,3]>0),np.hypot(xx-c[0],yy-c[1]),1e9); k=int(d.argmin()); o[str(i)]=[[k%500,k//500,'左']+(['估'] if d.min()>9 else [])]
    return o
def 猜双():
    o={}; yy,xx=np.mgrid[:500,:500]
    for i in range(J.N):
        W=J.武器(q.武器); P=[]; m=np.zeros((500,500),bool)
        for l in W['layers']+([W['middle_layer']] if W.get('middle_layer') else []):
            a=J.武器层(W['kind'],l,i).astype(int); m|=(a[...,3]>127)&(a[...,0]-a[...,2]>50)
        L,n=N.label(N.binary_dilation(m,np.ones((3,3)),iterations=2)); E=N.binary_erosion(J.素体(i)[...,3]>0)
        for k in range(1,n+1):
            y,x=np.where(m&(L==k))
            if len(x)<4: continue
            d=np.where(E,np.hypot(xx-x.mean(),yy-y.mean()),1e9); u=int(d.argmin())
            if d.min()<=14: P.append([len(x),u%500,u//500])
        P.sort(reverse=True); P=sorted(P[:2],key=lambda p:p[1]); o[str(i)]=[[p[1],p[2],h] for p,h in zip(P,'右左')]
    return o
def 点(f):
    o=jload(F) if F.is_file() else {str(i):[] for i in range(J.N)}; H=J.J['头心']; new=jload(f); 无=jload(NF) if NF.is_file() else {}
    for k,v in new.items():
        if isinstance(v,dict) and '无' not in v: continue
        for i in 帧号(k,J.N):
            无.pop(str(i),None)
            if isinstance(v,dict): 无[str(i)]=v['无']; o[str(i)]=[]
            else: o[str(i)]=v
    for k,v in new.items():
        if isinstance(v,dict) and '来自' in v:
            for i in 帧号(k,J.N): s=str(v['来自']); dx,dy=H[str(i)][0]-H[s][0],H[str(i)][1]-H[s][1]; o[str(i)]=[[p[0]+dx,p[1]+dy,*p[2:]] for p in o[s]]
    jsave(NF,无,None); return o
def 看(o):
    ids=帧号(q.帧,J.N); 色=lambda p:(70,150,255) if '估' in p[3:] else (255,40,40) if p[2]=='右' else (255,230,60) if p[2]=='左' else (0,220,0)
    for n in range(0,len(ids),q.每页):
        g=ids[n:n+q.每页]; B={i:bb((J.素体(i)[...,3]>0)|(J.原版(i)[...,3]>0)&(J.素体(i)[...,3]>0)) for i in g}; w=max(90,min(170,max(b[2]-b[0] for b in B.values())+14)); h=max(b[3]-b[1] for b in B.values())+12
        print(rel(格图(g,lambda i:[(z,(B[i][0]+B[i][2])//2-w//2,B[i][1]-6) for z in(J.素体(i),J.带武器(i,q.武器))],w,h,q.倍,q.每行,J.out/f'握点_{g[0]:03d}.png',尺=20,点=lambda i,r:[(p[0],p[1],色(p)) for p in o[str(i)]])))
if q.命令=='猜双': o=猜双(); jsave(F,o,None); 看(o)
if q.命令=='猜弓': o=猜弓(); jsave(F,o,None); 看(o)
if q.命令=='猜柄': o=猜柄(); jsave(F,o,None); 看(o)
if q.命令=='猜': o=猜(); jsave(F,o,None); 看(o)
if q.命令=='点': o=点(q.文件); jsave(F,o,None); 看(o)
if q.命令=='看': 看(jload(F))
if q.命令=='写':
    o=jload(F); r={}; 无=jload(NF) if NF.is_file() else {}; 旧=J.J.get('握点',{}); bad=[i for i,v in o.items() if any(p[2][0]=='?' for p in v)]
    if bad: raise 人话(f'这些帧的手还没分左右：{bad}')
    for i in range(J.N):
        v=o[str(i)]; d={k:x for k,x in 旧.get(str(i),{}).items() if k=='delay_ms'}
        if not v: r[str(i)]={**d,'grip_source':'agent',**({'held':False,'备注':无[str(i)]} if str(i) in 无 else {})}; continue
        P=[list(map(int,p[:2])) for p in v]; e=[p[2] for p in v if '估' in p[3:]]; r[str(i)]={**d,'grip':P[0] if len(P)==1 else P,'grip_source':'agent',**({'estimated':True} if e else {}),'held':True,'手':[p[2] for p in v],**({'备注':'、'.join(e)+'手被挡住，位置是估算'} if e else {})}
    J.J['握点']=r; J.存(); print('写入握点',sum('grip' in v for v in r.values()),'帧，其中含估算',sum('estimated' in v for v in r.values()))
