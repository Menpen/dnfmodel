"""看图: 把要看的地方截出来放大, 拼成一页, 打印路径, 直接打开看. 只读帧和落格, 只写 工作区/角色/看图(旧图自己清).
帧号都是文件号(从 0 数), 写“第13帧”才从 1 数. 写法见 手册/04_看图与查帧.md"""
from ctx import *
import re,merge
D=OUT/'看图'; PW,PH=1960,1640; KEEP=120; LM,HEAD,GAP=44,26,6      # 一页最大宽高: 再大, 看的时候会被缩小, 一格一格就看不清; KEEP=文件夹里最多留几张
底色={'灰底':(98,110,118),'亮底':(214,208,190),'暗底':(16,16,22),'绿底':(60,190,90)}      # 亮底找黑边和断口, 暗底找灰白边, 绿底找窟窿
倍={'整身':(3,6),'脸':(6,9),'腿':(4,8),'手':(6,9),'框':(10,18)}      # 平常几倍, 帧少到一页放得下时最多几倍
F1,F2,F3=font(15),font(13),font(11); 墙=(46,52,60)
# ---------- 选帧 ----------
def pick(a):
    """[帧号|区间|段05|动作名|全部…] -> (文件号列表, 名字)"""
    o=[]; act={}; T=re.sub('[,，、]',' ',' '.join(a)).split()
    for x in JOB['动作']:
        for n in{x['动作'],x['小段']}: act.setdefault(n,[]).extend(range(x['起'],x['止']+1))
    for t in T:
        m=re.fullmatch(r'(第?)(\d+)(?:[-~](\d+))?帧?',t)
        if m:
            k=1 if m[1] else 0; b,e=int(m[2])-k,int(m[3] or m[2])-k
            if not 0<=b<=e<NF: raise 人话(f'没有“{t}”：{NAME} 的文件号是 0–{NF-1}（“第1帧”= 文件 0）。')
            o+=range(b,e+1)
        elif t=='全部': o+=range(NF)
        elif re.fullmatch(r'段\d.*',t): n=re.match(r'段(\d+)(.*)',t); o+=SEGS['分段'][seg(n[1].zfill(2)+n[2])]['帧']
        elif t in act: o+=act[t]
        else: raise 人话(f'看不懂“{t}”。可以写：帧号 12、区间 14-20、第13帧、段05、动作名（{"、".join(list(act)[:14])}…）、全部')
    return list(dict.fromkeys(o)) if T else list(range(NF)),'+'.join(T)[:30] or '全部'
# ---------- 图从哪来 ----------
def png(d): return lambda i:rd(d/f'{i:04d}.png') if (d/f'{i:04d}.png').is_file() else None
def landed(L,want):
    """直接读落格结果(不会重新落格). L=[(段,种子,只要哪几帧)]; 沿用帧照来源帧挪过来"""
    P={}; al={i:v for i,v in merge.alias().items() if i in want}; want=set(want)|{v[0] for v in al.values()}
    for no,s,only in L:
        if not want&set(SEGS['分段'][seg(no)]['帧']): continue
        f=OUT/'落格'/f'{no}_s{s}.pkl'
        if not f.is_file(): print(f'  {no} 段种子 {s} 还没落格'); continue
        P.update({i:native(F) for i,F in pickle.load(open(f,'rb'))['p'].items() if i in want and (only is None or i in only)})
    for i,(j,dx,dy,_) in al.items():
        if j in P: P[i]=np.roll(P[j],(dy,dx),(0,1))
    return P.get
def src(n,ids):
    """来源 -> (短名, 取图函数 i -> 500 画布或 None). 成品 / 原版 / 落格(修补前) / 05:20261223(某段某种子) / 工作区/角色 下的文件夹名"""
    if n=='成品': return '新版',png(OUT/'帧')
    if n=='原版': return '原版',png(origin.frames(JOB))
    if n in('落格','修前'): return '修前',landed(merge.picks(),ids)
    if re.fullmatch(r'\d\d\w*:\d+',n): a,b=n.split(':'); return '种子\n'+b[-4:],landed([(a[:2],int(b),None)],ids)
    d=OUT/n if (OUT/n).is_dir() else Path(n)
    if not d.is_dir(): raise 人话(f'没有“{n}”这个来源。可以写：原版、落格、05:20261223（段:种子）、或 {rel(OUT)} 下的文件夹名')
    return d.name,png(d)
def armory(names):
    """-> [(武器代号, 中文名)], 叠武器的函数. 新版带前景层, 和打包后的样子一致"""
    sys.path.insert(0,str(ENG/'打包')); import front as f; from common import overlay as o
    w={k:v['label'] for k,v in o.weapons.items()}; L=[]
    for n in names or [o.default]:
        k=list(w) if n=='全部' else [k for k,v in w.items() if n in(k,v)]
        if not k: raise 人话(f'没有武器“{n}”。可选：全部、'+'、'.join(w.values()))
        L+=k
    def put_on(q,i,k,own):
        m=Image.fromarray(q)
        if own: return np.array(o.compose(m,i,'native',k))
        return np.array(f.compose(m,i,k,f.front_image(i,m)))
    return [(k,w[k]) for k in dict.fromkeys(L)],put_on
# ---------- 截哪里 ----------
def grips(i):
    g=JOB.get('握点',{}); f=RD/'握点.json'; g={**g,**(jload(f) if f.is_file() else {})}.get(str(i),{}).get('grip') or []
    return [tuple(p) for p in(g if g and isinstance(g[0],(list,tuple)) else [g] if g else [])]
def windows(i,kind,Q,box,pad):
    """-> [(补充标题, (x0,y0,x1,y1) 500 画布, 边上要指出的横竖位置)]. Q=这一帧的几张图(没叠武器)"""
    x,y=[v-100 for v in HDV[i]]
    if kind=='框': l,t,r,b=box; return [('',(x+l,y+t,x+r+1,y+b+1),None)]
    if kind=='脸': return [('',(x-22,y-22,x+22,y+22),None)]
    if kind=='手': g=[(int(u),int(v)) for u,v in grips(i)]; return [(f'握点{n+1}' if len(g)>1 else '',(u-20,v-20,u+21,v+21),(u,v)) for n,(u,v) in enumerate(g)]
    Q=[q[...,3]>0 for q in Q if q is not None and q[...,3].any()]
    if not Q: return []
    m=np.any(Q,0); x0,y0,x1,y1=bb(m)
    if kind=='整身': return [('',(x0-4-pad,y0-4-pad//2,x1+4+pad,y1+4),None)]
    y0=max(y0,y1-66); m[:y0]=0; x0,_,x1,_=bb(m); return [('',(x0-4,y0,x1+4,y1+4),(None,bb(Q[0])[3]))]      # 腿: 最下面 66 行; 两边短线 = 第一排那张的鞋底
# ---------- 画 ----------
def tile(q,b,z,bg,mark=None,hd=None):
    """截一块放大. mark=在四边画短线指出这个位置(不挡画面); hd=按头心画坐标格, 上边和左边写数字"""
    t=Image.fromarray(q).crop(b); w,h=t.size; t=t.resize((w*z,h*z),0); m=Image.new('RGB',t.size,bg); m.paste(t,(0,0),t); d=ImageDraw.Draw(m); W,H=m.size; R_=(255,60,60)
    if mark:
        X,Y=mark
        if X is not None: X=(X-b[0])*z+z//2; d.line((X,0,X,z),fill=R_,width=2); d.line((X,H-z,X,H),fill=R_,width=2)
        Y=(Y-b[1])*z+(0 if X is None else z//2); d.line((0,Y,z*2,Y),fill=R_,width=2); d.line((W-z*2,Y,W,Y),fill=R_,width=2)
    if not hd: return m
    a=np.asarray(m).astype(float); ink=255 if sum(bg)<380 else 0; o=Image.new('RGB',(W+26,H+14),墙); d=ImageDraw.Draw(o)
    for ax,n,c0 in((1,w,b[0]-hd[0]),(0,h,b[1]-hd[1])):
        for c in range(n):
            k=.45 if (c+c0)%5==0 else .15 if z>=9 else 0; s=(slice(None),c*z) if ax else (c*z,slice(None)); a[s]=a[s]*(1-k)+ink*k
            if (c+c0)%5==0: d.text((26+c*z+z//2,7) if ax else (23,14+c*z+z//2),str(c+c0),font=F3,fill=(255,255,255),anchor='mm' if ax else 'rm')
    o.paste(Image.fromarray(a.astype(np.uint8)),(26,14)); return o
def flow(S,z,k,ex,ey):
    """排版: S=每格 (宽,高), 一格里上下 k 张 -> [页[行[下标]]]"""
    L=[]; x=PW+1; P=[[]]; y=HEAD
    for n,(w,h) in enumerate(S):
        if x+w*z+ex>PW: L.append([]); x=LM
        L[-1].append(n); x+=w*z+ex+GAP
    for l in L:
        t=20+k*(max(S[n][1] for n in l)*z+ey+GAP)
        if P[-1] and y+t>PH: P.append([]); y=HEAD
        P[-1].append(l); y+=t
    return P
def zoom(S,k,z0,hi,ex=0,ey=0):
    """放得进一页就尽量放大; 放不进就用平常倍数分页; 单格比一页还大才缩小"""
    ok=lambda z:max(w for w,_ in S)*z+ex+LM<=PW and HEAD+20+k*(max(h for _,h in S)*z+ey+GAP)<=PH; z=next((z for z in range(hi,z0,-1) if ok(z) and len(flow(S,z,k,ex,ey))==1),z0)
    while z>1 and not ok(z): z-=1
    return z
def put_pages(name,head,T,labels,z,ex=0,ey=0):
    """T=[(标题, (宽,高) 格, 画图函数 -> 每排一张; None=缺帧, False=留空)] -> 存成几页, 返回路径. 同一行脚底对齐"""
    D.mkdir(parents=True,exist_ok=True); name=re.sub(r'[\\/:*?"<>|\s]+','-',name); k=len(labels); S=[t[1] for t in T]; P=flow(S,z,k,ex,ey); out=[]; w_=lambda j:S[j][0]*z+ex+GAP
    [f.unlink() for f in D.glob('*.png') if re.fullmatch(re.escape(name)+r'_\d\d+\.png',f.name)]
    for n,pg in enumerate(P):
        G=[(l,max(S[j][1] for j in l)*z+ey) for l in pg]; im=Image.new('RGB',(max(520,LM+max(sum(map(w_,l)) for l in pg)),HEAD+sum(20+k*(h+GAP) for _,h in G)),墙); d=ImageDraw.Draw(im); y=HEAD; d.text((6,3),head+(f'　第 {n+1}/{len(P)} 页' if len(P)>1 else ''),font=F1,fill=(200,210,220))
        for l,h in G:
            x=LM
            for r,t in enumerate(labels): d.multiline_text((3,y+24+r*(h+GAP)),t if '\n' in t else '\n'.join(t[c:c+3] for c in range(0,min(len(t),12),3)),font=F2,fill=(255,255,255))
            for j in l:
                t=T[j][0]; f=next((f for f in(F1,F2) if d.textlength(t,font=f)<w_(j)),None); d.text((x+1,y+1),t if f else re.sub('（.*?）','',t),font=f or F2,fill=(255,235,90))
                for r,q in enumerate(T[j][2]()):
                    Y=y+20+r*(h+GAP)
                    if q is None: d.text((x+4,Y+6),'缺帧',font=F2,fill=(255,130,120))
                    elif q: im.paste(q,(x,Y+h-q.size[1]))
                x+=w_(j)
            y+=20+k*(h+GAP)
        f=D/f'{name}_{n+1:02d}.png'; im.save(f); out.append(f); print(f'  {f.as_posix()}'+(f'　{T[pg[0][0]][0].split("（")[0]} 到 {T[pg[-1][-1]][0].split("（")[0]}' if len(P)>1 else ''),flush=True)
    old=sorted((f for f in D.glob('*_[0-9][0-9]*.png') if f not in out),key=lambda f:f.stat().st_mtime); [f.unlink() for f in old[:max(0,len(old)+len(out)-KEEP)]]; return out
def letters(i,q,b,hd):
    """把一块写成字母图案, 改几个字母就能贴进 修补.json"""
    C={}; A='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'; x,y=b[0]-hd[0],b[1]-hd[1]
    L=[''.join('.' if not c[3] else C.setdefault(tuple(map(int,c[:3])),A[min(len(C),61)]) for c in r) for r in np.asarray(Image.fromarray(q).crop(b))]
    J=lambda v:json.dumps(v,ensure_ascii=False); print(f'文件 {i}，第一行 = 头心下 {y}，第一列 = 头心右 {x}。改几个字母贴进 修补.json（没改的换成 . ，要擦的写 - ）：\n  {{"做":"补","帧":{i},"在":[{x},{y}],"图案":[\n'+',\n'.join('   '+J(r) for r in L)+f'],\n   "颜色":{J({v:list(k) for k,v in C.items()})}}}')
# ---------- 动图 ----------
def gif(t,r=None):
    """拆成静帧, 重放的不重复出. r=(从第几张, 到第几张)"""
    f=next((f for f in(Path(t),OUT/'成品'/t) if t.lower().endswith('.gif') and f.is_file()),None)
    if not f: L=sorted((OUT/'成品').glob(f'*{ {"全部":"全动作","":"常用动作"}.get(t,t)}*.gif'),key=lambda f:f.stat().st_mtime); f=L[-1] if L else None
    if not f: raise 人话(f'没找到动图“{t or "常用"}”。先运行：新工艺.cmd GIF {NAME}，或写 GIF 的完整路径')
    im=Image.open(f); T=[]; seen=set(); half=im.size[0]>900; ms=0      # 对比 GIF 本来就是 2 倍, 太宽的缩回一半, 像素不会糊
    for n in range(im.n_frames):
        im.seek(n); q=im.convert('RGB'); k=hash(q.tobytes())
        if k not in seen and(not r or r[0]<=n+1<=r[1]): seen.add(k); q=q.reduce(2) if half else q; T.append((f'第{n+1}张 {ms/1000:.2f}秒',q.size,lambda q=q:[q]))
        ms+=im.info.get('duration',0)
    print(f'{f.name}：{im.n_frames} 张，'+(f'只看第 {r[0]}–{r[1]} 张' if r else f'去掉重放剩 {len(T)} 张'))
    if not T: raise 人话(f'动图只有 {im.n_frames} 张，没有第 {r[0]}–{r[1]} 张')
    return put_pages('动图_'+f.stem+(f'_{r[0]}-{r[1]}' if r else ''),f.name,T,[''],1)
# ---------- 命令 ----------
def take(a,k,n=99):
    """取出 --选项 后面的值; 没写这个选项返回 None"""
    if k not in a: return None
    i=a.index(k); a.pop(i); o=[]
    while i<len(a) and not a[i].startswith('--') and len(o)<n: o.append(a.pop(i))
    return o
def nums(v,k,n):
    if v is None: return None
    try: o=[int(x) for x in re.split('[,，]',v[0])]; assert len(o)==n; return o
    except (IndexError,ValueError,AssertionError): raise 人话(f'{k} 后面要写 {n} 个数，例如：{k} '+('-8,-4,10,12（左,上,右,下，相对头心）' if n==4 else '6'))
def options(a):
    fl=lambda k:k in a and not a.remove(k); o=dict(框=nums(take(a,'--框',1),'--框',4),倍=nums(take(a,'--倍',1),'--倍',1),来源=(take(a,'--来源',1) or ['成品'])[0],对=[x for t in take(a,'--对') or [] for x in re.split('[,，]',t) if x],武器=take(a,'--武器'))
    if fl('--对原版'): o['对'].insert(0,'原版')
    o['看']=next((k for k in('脸','腿','手') if fl('--'+k)),'框' if o['框'] else '整身'); o['底']=[k for k in 底色 if fl('--'+k)] or ['灰底']; o.update({k:fl('--'+k) for k in('标格','字','连看','定妆','空手')}); o['标格']|=o['看']=='框'
    if o['看']=='手': o['对']=['原版',*o['对']]; o['武器']=o['武器'] if o['空手'] or o['武器'] else []      # 看手就是看有没有握住: 默认对着原版、叠上武器
    bad=[x for x in a if x.startswith('--')]
    if bad: raise 人话(f'没有“{bad[0]}”这个选项。看哪里：--脸 --腿 --手 --框 左,上,右,下；怎么看：--对原版 --对 落格 --来源 落格 --武器 [全部] --倍 6 --亮底 --暗底 --绿底 --标格 --字 --连看 --定妆；拆动图：--GIF')
    return o
def main(a):
    a=list(a); g=take(a,'--GIF',2)
    if g is not None: r=next((re.fullmatch(r'(\d+)(?:[-~](\d+))?',x) for x in g if x[0].isdigit() and not x.lower().endswith('.gif')),None); return gif(next((x for x in g if not r or x!=r[0]),''),r and (int(r[1]),int(r[2] or r[1])))
    o=options(a); ids,name=pick(a); me,kind=o['来源'],o['看']; ex,ey=(26,14) if o['标格'] else (0,0)
    if me=='成品' and not any((OUT/f'帧/{i:04d}.png').is_file() for i in ids): me='落格'; print('这几帧还没有成品，看的是落格（修补前）')
    R=[src(n,ids) for n in(*dict.fromkeys(o['对']),me)]; W,arm=armory(o['武器']) if o['武器'] is not None else ([(None,'')],None); V=[]; lost=[]
    for i in ids: q=windows(i,kind,[f(i) for _,f in R],o['框'],18 if arm else 0); V+=[(i,*v) for v in q]; lost+=[] if q else [i]
    if lost: print(f'  {len(lost)} 帧{"没登记握点" if kind=="手" else "没有图"}，跳过：{lost[:20]}{"…" if len(lost)>20 else ""}')
    if not V: raise 人话('没有可看的。'+('这几帧原版手里没有武器，去掉 --手 看整身' if kind=='手' else f'先运行：新工艺.cmd 合成 {NAME}'))
    if o['连看']: u=tuple(f(v[2][n] for v in V) for n,f in enumerate((min,min,max,max))); V=[(i,t,u,m) for i,t,_,m in V]      # 都截画布上同一块, 相邻帧一跳就看得出来
    def draw(i,k,b,m):
        hd=tuple(v-100 for v in HDV[i]) if o['标格'] else None; A=[q if q is None or not k else arm(q,i,k,t=='原版') for t,q in((t,f(i)) for t,f in R)]; return [None if q is None else tile(q,b,z,底色[g],m,hd) for g in o['底'] for q in A]
    T=[(' '.join(x for x in(f'{i:04d}（第{i+1}帧）',n if len(W)>1 else '',t) if x),(b[2]-b[0],b[3]-b[1]),lambda i=i,k=k,b=b,m=m:draw(i,k,b,m)) for i,t,b,m in V for k,n in W]; rows=[t+(b[0] if len(o['底'])>1 else '') for b in o['底'] for t,_ in R]
    for t in('背面','正面') if o['定妆'] else ():      # 排在最前面, 同一个倍数, 比大小和颜色
        if sheet_file(t): q=crop(sheet(t)); c=int(np.where(q[:12,:,3].any(0))[0].mean()); q=q[:44,max(0,c-22):c+22] if kind=='脸' else q[-66:] if kind=='腿' else q; T.insert(0,(f'定妆{t}',q.shape[1::-1],lambda q=q:[False]*(len(rows)-1)+[tile(q,(0,0,*q.shape[1::-1]),z,底色[o['底'][-1]])]))
    z0,hi=倍[kind]; z=o['倍'][0] if o['倍'] else zoom([t[1] for t in T],len(rows),max(z0,6) if o['标格'] else z0,hi,ex,ey); print(f'{NAME} {kind} {len(ids)-len(lost)} 帧，{z} 倍')
    way=[kind,*([me] if me!='成品' else []),*(f'对{x}' for x in dict.fromkeys(o['对']) if kind!='手' or x!='原版'),*(['全部武器' if len(W)>1 else W[0][1]] if o['武器'] else ['叠武器'] if arm and kind!='手' else []),*(b for b in o['底'] if o['底']!=['灰底']),*(k for k in('连看','定妆','空手') if o[k])]
    r=put_pages('_'.join([*way,name]),f'{NAME}　{kind}　{z} 倍　上到下：{"、".join(rows).replace(chr(10),"")}',T,rows,z,ex,ey)
    if o['字']:
        for i,_,b,_ in V[:8]:
            q=R[-1][1](i)
            if q is not None: letters(i,q,b,tuple(v-100 for v in HDV[i]))
    return r
