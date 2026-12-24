"""人偶换色. 喂给录像的人偶穿的是原版默认装: 光腿、黑靴、长发、敞开的上身, 这些有时会漏进新角色. 定妆和默认装差得远时, 录之前先把人偶这几块改成接近新角色的颜色.
角色.json:  "人偶":{"腿":"深","鞋":[236,230,240]}      没写的部位照原版; 不写这一项就完全不换
  腿  裙摆到鞋之间光着的大腿小腿, 连同裙下的底裤      身  光着的躯干和手臂(脸和脖子不动)
  衣 裤 鞋 腰带 帽 发  整层换色      发 还可以写 "短": 默认装是长发而新角色是短发, 离头远的头发当成衣服画
颜色: "深" 黑裤袜那样的深色 / "白" 白长袜那样的浅色 / [红,绿,蓝]. 明暗都照原版, 所以还看得出褶子和前后腿
腿 写 "白" 时, 裤 和 鞋 也写 "白", 不然白腿接黑靴筒会被录成过膝袜的袜口. 别写成鲜蓝: 走路、跑步那两段靠鲜蓝色认远侧的手脚.
改了人偶, 描述.json 的 perf(原版人物长什么样)和 no(不能带过来的东西)要跟着改. 然后重新 准备, 看控制图"""
from ctx import *
层={'衣':'coat','裤':'pants','鞋':'shoes','腰带':'belt','帽':'cap','发':'hair'}; SE=np.ones((3,3),bool); YY,XX=np.mgrid[:700,:700]; LUM=np.array([.3,.59,.11])
光腿=('女枪手','女法师','女圣职者','守护者','弓箭手','帝国骑士','女鬼剑')      # 默认装看得到腿的职业; 其余职业腿上是长裤, 要换写 裤
def on():
    q=CFG.get('人偶'); return q if isinstance(q,dict) and q else None
def check(q):
    for k,v in q.items():
        if k not in('腿','身',*层): raise 人话(f'角色.json 的“人偶”里没有“{k}”，可以写：腿、身、{"、".join(层)}')
        if not(v in('深','白') or (k=='发' and v=='短') or (isinstance(v,list) and len(v)==3)): raise 人话(f'角色.json 的“人偶”里“{k}”的颜色写错了：写 "深"、"白" 或 [红,绿,蓝]')
def color(v,c,skin):
    """v 原来的明暗 0-1 -> 新颜色. 皮肤本来就亮, 按比例; 深色的布和皮要抬起来, 用开方"""
    if isinstance(c,str) and c=='深': return np.array([24,22,32])+v*np.array([66,62,78])
    if isinstance(c,str): return np.array([120,120,142])+v*np.array([150,150,128]) if skin else np.array([112,112,136])+np.sqrt(v)*np.array([160,160,136])
    return np.array(c)*(.42+.6*np.sqrt(v))
def owner(i,o):
    """每格是哪一层. 职业自己的人偶会去掉长发, 露出来的格子重新认"""
    G=JOB['叠层顺序']; own=np.pad(origin.owner(JOB)[i].astype(int),100,constant_values=-1); d=(o[...,3]>0)&(o!=O_(i)).any(-1)&np.isin(own,[k for k,l in enumerate(G) if l.startswith('hair')])
    if d.any():
        import kitlink; s=kitlink.source(JOB); own[d]=-1
        for k,l in enumerate(G):
            if not l.startswith('hair'): own[100:600,100:600][d[100:600,100:600]&(np.array(s.layer_world(l,i))[...,3]>127)]=k
    return own
def legs(i,own,C,far):
    """-> (光着的腿, 裙下的浅紫底裤). far 离头够远的格"""
    G=JOB['叠层顺序']; p=lambda n:np.isin(own,[k for k,l in enumerate(G) if l.startswith(n)]); shoe,skirt,S=p('shoes'),p('pants'),p('skin')&far; lab,n=N.label(S,SE); ns,nk=N.binary_dilation(shoe,SE),N.binary_dilation(skirt,SE); m=np.zeros_like(S); bare=JOB['职业'] in 光腿
    for k in range(1,n+1):
        q=lab==k; slit=JOB['职业']=='女圣职者' and i in HD and q.sum()>=3 and np.hypot(XX-HD[i][0],YY-HD[i][1])[q].min()>30      # 这个职业大衣开缝里会单独露出一块大腿, 哪边都不挨; 手有臂甲盖着, 不会认错
        if (q&ns).any() or bare and (q&nk).sum()>=4 and q.sum()>=6 or slit: m|=q      # 凉鞋露出的脚趾也算
    if JOB['职业']=='女鬼剑':      # 这个职业的大腿画在裤子层里, 按肤色找
        mx,mn=C.max(-1),C.min(-1); s=(mx-mn)/np.maximum(mx,1); T=(skirt|shoe)&far&(C[...,0]>=C[...,1])&(C[...,1]>=C[...,2]-14); t=T&(mx>150)&(s<.34); lab,n=N.label(t,SE); z=np.bincount(lab.ravel()); t=(lab>0)&(z[lab]>=12); m|=t|(T&(mx>85)&(s<.5)&N.binary_dilation(t,SE))
    lav=skirt&(C[...,2]>C[...,1]+10)&(C[...,2]>=C[...,0]-8)&(C.sum(-1)>330); return m,lav&N.binary_dilation(m,SE,iterations=5)
def wear(i,o,q):
    o=o.copy(); a=o[...,3]>0; C=o[...,:3].astype(int); v=(C@LUM/255)[...,None]; own=owner(i,o); r=np.hypot(XX-HD[i][0],YY-HD[i][1]) if i in HD else np.full(a.shape,99.); m,lin=legs(i,own,C,r>15); new=C.astype(float); G=JOB['叠层顺序']
    def put_(k,z,skin=False):
        z=z&a; new[z]=color(v[z],q[k],skin)
    for k,n in 层.items():
        z=np.isin(own,[j for j,l in enumerate(G) if l.startswith(n)])&~m&~lin
        if k=='发' and q.get(k)=='短': z&=a&(r>12); b=B_(i); w=np.where(b[...,3:]>0,b[...,:3],60)@LUM/255; new[z]=color(w[z][:,None],q['衣'],False) if q.get('衣') else np.array([20,18,22])+w[z][:,None]*np.array([42,40,46])
        elif k in q: put_(k,z)
    if '腿' in q: put_('腿',m,True); z=lin&a; new[z]=color(v[z],'深',True) if q['腿']=='深' else np.array([26,32,70])+v[z]*np.array([20,24,50])
    if '身' in q: put_('身',np.isin(own,[j for j,l in enumerate(G) if l.startswith('skin')])&~m&(r>15),True)
    o[...,:3]=new.clip(0,255).astype(np.uint8); return o
def doll(base,i,tint,coat):
    """base = 没换色的人偶(职业自己的或默认的). 远侧肢体的蓝色最后染, 免得被盖掉"""
    q=on(); check(q); a=base(i,0,coat); o=wear(i,a,q)
    if tint: b=base(i,1,coat); t=(a!=b).any(-1); v=np.clip(o[...,:3].astype(float)@[.3,.59,.11]/255*.6+.4,0,1)[...,None]; o[...,:3]=np.where(t[...,None],v*[60,110,255],o[...,:3]).astype(np.uint8)
    return o
