"""修补指令: 个别帧的小修写在 角色目录/修补.json, 不用写程序. 合成时自动做, 排在“引擎:沿用”前面; 想换位置, 在 角色.json 的“修补”里写 "指令:组名"("指令" = 其余各组).
{"组名":[{"做":"搬",…},{"做":"擦",…}], "_说明":"下划线开头的不做"}      一组里从上往下做
坐标 = 离头心 [右,下], 框 = [左,上,右,下] 含两端, 和 看 --框/--标格/--字、查帧 给的数一样. 帧 = 文件号 12 | "14-20" | [12,"14-20"] | "全部". 颜色 [红,绿,蓝] 自动换成定妆图里最近的色
选格子(都不写 = 整帧): 框(一个或几个)  圈(多边形的点)  只{"亮":[60,100],"饱和":…,"红减蓝":…,"色":[颜色…]}(从 ≤ 值 < 到, 不限写 null)  除了(写法同 只, 可以几条)  留边:true(最外一圈轮廓不动)
 搬    从 到 [移] [盖:"盖住"|"填空"|"整块"] [翻] [先擦:框] [不碰:框]   头心对头心搬过去再挪“移”; 整块 = 连空格一起搬. 整帧搬 = 整帧换掉
 擦    帧 [碎点:n]        擦成透明, 顺手去掉断开的 ≤n 格小块
 补    帧 格[[右,下,颜色]…] 或 在 图案 颜色  [只描:true]      图案 . 不动  - 擦掉; 只描 = 空的地方不画
 改色  帧 新 | 换[[旧, 新色]…]      旧 = 一个颜色 | 几个颜色 | 写法同 只. 都按改之前的颜色认
 移    帧 移              整帧或选中的格子平移
 翻    帧                 左右翻: 没写框以头心为轴, 写了框在框里翻
 伸    帧 行[上,下] 列 格      从这一列起整行往外推几格(负 = 往左), 空出来的照这一列填: 拳头够不到武器时拉长前臂
 填洞  帧 框|在 [色] [最多:14]   填掉碰到框(或“在”周围 2 格)的小洞; 不写色 = 照最近的格子
 清碎  帧 格数            去掉断开的小块"""
from repair import *
FILE=RD/'修补.json'; 选=('框','圈','只','除了','留边'); W=np.array([.299,.587,.114])
词={'搬':('从 到','移 盖 翻 先擦 不碰'),'擦':('帧','碎点'),'补':('帧','格 在 图案 颜色 只描'),'改色':('帧','新 换'),'移':('帧 移',''),'翻':('帧',''),'伸':('帧 行 列 格',''),'填洞':('帧','在 色 最多'),'清碎':('帧 格数','')}
def frames(v,P=()):
    o=[]
    for t in v if isinstance(v,list) else [v]:
        if t=='全部': o+=[i for i in sorted(P) if i in HDV]; continue
        a,_,b=str(t).partition('-'); a,b=int(a),int(b or a)
        if not 0<=a<=b<NF: raise ValueError(f'没有文件 {t}（全套是 0–{NF-1}）')
        o+=range(a,b+1)
    return list(dict.fromkeys(o))
def area(hd,b):
    m=np.zeros((700,700),bool)
    for q in b if isinstance(b[0],list) else [b]:
        if len(q)!=4 or q[0]>q[2] or q[1]>q[3]: raise ValueError(f'框 {q} 不对，要按 [左,上,右,下] 写四个数')
        m[hd[1]+q[1]:hd[1]+q[3]+1,hd[0]+q[0]:hd[0]+q[2]+1]=1
    return m
def test(F,c):
    C_=F[...,:3].astype(int); m=np.ones((700,700),bool); V={'亮':lambda:C_@W,'饱和':lambda:C_.max(-1)-C_.min(-1),'红减蓝':lambda:C_[...,0]-C_[...,2]}
    for k,v in c.items():
        if k=='色': m&=same(F,v)
        elif k in V: q=V[k](); m&=(q>=(-999 if v[0] is None else v[0]))&(q<(999 if v[1] is None else v[1]))
        else: raise ValueError(f'“只/除了”里没有“{k}”，可以写：亮、饱和、红减蓝、色')
    return m
def same(F,v): return np.any([(F[...,:3]==near(c)).all(-1) for c in(v if isinstance(v[0],list) else [v])],0)
def where(F,hd,d):
    """选中的格子, 空格也算(要不要空格由各指令自己定)"""
    m=np.zeros((700,700),bool)
    if d.get('框'): m|=area(hd,d['框'])
    if d.get('圈'): m|=poly(hd,d['圈'])
    if not(d.get('框') or d.get('圈')): m[:]=1
    if d.get('只'): m&=test(F,d['只'])
    for c in(lambda v:v if isinstance(v,list) else [v])(d.get('除了') or []): m&=~test(F,c)
    return m&N.binary_erosion(op(F)) if d.get('留边') else m
def mirror(hd,d):
    """左右翻的轴: 原来第 X 列 -> 返回值-X"""
    if not(d.get('框') or d.get('圈')): return 2*hd[0]
    x0,_,x1,_=bb(where(np.zeros((700,700,4),np.uint8),hd,{k:d[k] for k in('框','圈') if k in d})); return x0+x1-1
def lay(F,S,m,X,Y,ok=None):
    """S 里选中的 m 格画到 F 的 (X,Y)"""
    ys,xs=np.where(m); k=(X>=0)&(X<700)&(Y>=0)&(Y<700); k&=ok[Y.clip(0,699),X.clip(0,699)] if ok is not None else True; F[Y[k],X[k]]=S[ys[k],xs[k]]
def do(P,d):
    """做一条 -> 动过的帧"""
    k=d['做']; T=[i for i in frames(d['到' if k=='搬' else '帧'],P) if i in P]
    if k=='搬':
        j=int(d['从'])
        if j not in P: return []
        S=P[j].copy(); h=HDV[j]; m=where(S,h,d)&(True if d.get('盖')=='整块' else op(S)); ys,xs=np.where(m); dx,dy=d.get('移',(0,0)); xs=mirror(h,d)-xs if d.get('翻') else xs
    for i in T:
        F=P[i]=P[i].copy(); hd=x,y=HDV[i]
        if k=='搬':
            if not any(d.get(q) for q in 选): F[:]=0
            if d.get('先擦'): F[area(hd,d['先擦'])]=0
            ok=~area(hd,d['不碰']) if d.get('不碰') else np.ones((700,700),bool); lay(F,S,m,xs-h[0]+x+dx,ys-h[1]+y+dy,ok&~op(F) if d.get('盖')=='填空' else ok)
        elif k=='擦':
            F[where(F,hd,d)]=0
            if d.get('碎点'): specks(F,d['碎点'])
        elif k=='补':
            L=list(d.get('格',[])); a,b=d.get('在',(0,0))
            for r,s in enumerate(d.get('图案',[])): L+=[(a+q,b+r,None if c=='-' else d['颜色'][c]) for q,c in enumerate(s) if c!='.']
            for u,w,c in L:
                if c is None: F[y+w,x+u]=0
                elif F[y+w,x+u,3] or not d.get('只描'): F[y+w,x+u]=[*near(c),255]
        elif k=='改色':
            m=where(F,hd,d)&op(F); O=F.copy()
            for a,b in d.get('换',[]): F[m&(test(O,a) if isinstance(a,dict) else same(O,a)),:3]=near(b)
            if '新' in d: F[m,:3]=near(d['新'])
        elif k in('移','翻'):
            S=F.copy(); m=where(S,hd,d); m&=op(S); ys,xs=np.where(m); F[m]=0; dx,dy=d['移'] if k=='移' else (0,0); lay(F,S,m,(xs if k=='移' else mirror(hd,d)-xs)+dx,ys+dy)
        elif k=='伸':
            c,D=x+d['列'],d['格']
            for r in range(y+d['行'][0],y+d['行'][1]+1):
                R=F[r].copy()
                if D>0: F[r,c+D:c+90]=R[c:c+90-D]; F[r,c:c+D]=R[c]
                else: F[r,c-90:c+D+1]=R[c-90-D:c+1]; F[r,c+D+1:c+1]=R[c]
        elif k=='填洞':
            u,w=d.get('在',(0,0)); h,_=N.label(~op(F)); q=area(hd,d.get('框') or [u-2,w-2,u+2,w+2]); g=np.isin(h,[n for n in np.unique(h[q]) if n and n!=h[0,0] and (h==n).sum()<=d.get('最多',14)])
            if d.get('色'): F[g]=[*near(d['色']),255]
            else: v=N.distance_transform_edt(~op(F),return_distances=False,return_indices=True); F[g]=F[v[0][g],v[1][g]]
        elif k=='清碎': specks(F,d['格数'])
    return T
def load():
    """读进来先查一遍写法, 写错了说清楚是哪一条"""
    try: T=json.loads(FILE.read_text('utf-8-sig'))
    except json.JSONDecodeError as e: raise 人话(f'{rel(FILE)} 第 {e.lineno} 行第 {e.colno} 个字附近写得不对（多半是少了逗号、引号或括号）')
    T={g:L for g,L in T.items() if not g.startswith('_')}
    for g,L in T.items():
        for n,d in enumerate(L if isinstance(L,list) else [L],1):
            say=lambda t:人话(f'{FILE.name}“{g}”第 {n} 条：{t}')
            if not isinstance(d,dict) or d.get('做') not in 词: raise say(f'“做”要写 {"、".join(词)} 里的一个')
            a,b=(v.split() for v in 词[d['做']]); miss=[k for k in a if k not in d]; more=[k for k in d if k not in(*a,*b,*选,'做') and not k.startswith('_')]
            if miss: raise say(f'少了“{miss[0]}”')
            if more: raise say(f'“{d["做"]}”没有“{more[0]}”这个词，可以写：{"、".join([*a,*b,*选])}（想写说明，词前面加下划线）')
            if d['做']=='改色' and not('新' in d or '换' in d): raise say('要写“新”或者“换”')
            if d['做']=='填洞' and not('框' in d or '在' in d): raise say('要写“框”或者“在”')
            lost=set(''.join(d.get('图案',[])))-set('.-')-set(d.get('颜色',{}))
            if lost: raise say(f'图案里的 {"、".join(sorted(lost))} 没写颜色（. = 不动，- = 擦掉）')
            if d.get('盖','盖住') not in('盖住','填空','整块'): raise say('“盖”只能写 盖住、填空、整块')
    return T
def run(P,g=''):
    T=load(); L=CFG.get('修补',['引擎:沿用']); al={int(k):v[0] for k,v in SEGS['沿用'].items()}; me='指令'+(f':{g}' if g else ''); later='引擎:沿用' in (L[L.index(me):] if me in L else L)
    if g and g not in T: raise 人话(f'{FILE.name} 里没有“{g}”这一组，现有：{"、".join(T) or "空的"}')
    for k in [g] if g else [k for k in T if f'指令:{k}' not in L]:
        done={}
        for n,d in enumerate(T[k],1):
            say=lambda t:print(f'    “{k}”第 {n} 条 {d["做"]}：{t}')
            try:
                I=frames(d['到' if d['做']=='搬' else '帧'],P); old={i:P[i] for i in I if i in P}; T_=do(P,d)
            except (ValueError,TypeError,KeyError,IndexError) as e: raise 人话(f'{FILE.name}“{k}”第 {n} 条（{d["做"]}）：{e if isinstance(e,ValueError) else "数字或格式写得不对（"+str(e)+"）"}')
            for i in [*([d['从']] if d['做']=='搬' else []),*I]:
                if i in P: continue
                say(f'文件 {i} 没有图，跳过'+(f'（它沿用文件 {al[i]}：改 {al[i]}，或者把 "{me}" 登记到 引擎:沿用 后面）' if i in al else ''))
            c={i:int((native(P[i])!=native(old[i])).any(-1).sum()) for i in T_}
            if T_ and d['做']!='清碎' and not any(c.values()): say('一格也没改到，检查框和颜色')
            for i,v in c.items():
                done[i]=done.get(i,0)+v
                if v and later and i in al: say(f'文件 {i} 沿用文件 {al[i]}，后面会被盖掉：改 {al[i]}，或者把 "{me}" 登记到 引擎:沿用 后面')
                if v and not later and i in al.values(): say(f'文件 {i} 改了，但沿用它的 {[a for a,b in al.items() if b==i]} 已经复制过，不会跟着改')
        L_=[f'{i:04d} 改 {v} 格' for i,v in sorted(done.items()) if v]; print(f'    {k}：'+('　'.join(L_[:12])+(f'　…共 {len(L_)} 帧' if len(L_)>12 else '') or '没有改动'))
