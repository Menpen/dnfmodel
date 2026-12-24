"""握点 角色 --前景 [--上限 29] [--帧 12,13]   出包前跑: 全部帧 x 全部武器, 找“原版被身体挡住、新人物却让武器露在身前”的地方.
打包 会自动跑一遍(有问题就停下并出图); 这个另外还查“多盖”: 原版看得见的武器被新人物挡住.
按 角色.json 现在的前景层名单和规则算(名单内的帧算加了前景层以后还剩多少). 只读角色、只读成品, 配置写到自己的临时目录, 不打包.
超过上限的列出来; --图 另出放大对照(左原版 中现在 右全部加进名单后), 数字只用来找, 对错看图定.
可选 --预设 文件.json: 不用角色现在的前景层设定, 换成这个文件里的(试名单用)."""
import sys,os,argparse
from pathlib import Path
R=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser(); a.add_argument('角色'); a.add_argument('--上限',type=int,default=29); a.add_argument('--每页',type=int,default=12); a.add_argument('--图',action='store_true'); a.add_argument('--帧'); a.add_argument('--预设')
a.add_argument('--weapon',choices=['all'],help='前景检查一律对照全部武器，省略也一样')
q=a.parse_args(); sys.argv=['x']; os.environ['XGY_ROLE']=q.角色
sys.path.insert(0,str(R/'打包')); sys.path.insert(0,str(R)); sys.dont_write_bytecode=True
import kitlink; W=kitlink.WORK; TMP=W/'补职业'/'_查前景'/q.角色
class 只读:      # 打包配置写到临时目录, 其余照旧
    def __truediv__(s,x): return TMP if x=='打包配置' else W/x
kitlink.WORK=只读(); _u=kitlink.use_dnf
def u():
    _u(); os.environ['DNFMODEL_HOME']=str(TMP); import dnfmodel_env as e; e.WORK=Path(os.environ['DNFMODEL_HOME'])
kitlink.use_dnf=u
import ctx,json
if q.预设: ctx.CFG['前景层']=json.load(open(q.预设,encoding='utf-8'))
import front as f; from common import *; import numpy as np; from PIL import ImageDraw; [print('  注意：'+t) for t in f.idle()]
多={}; lab={k:w['label'] for k,w in overlay.weapons.items()}; cur=list(f.FRAMES); hit={}; most=[]; ids=[int(x) for x in q.帧.split(',')] if q.帧 else range(N)
for i in ids:
    im=read_frame(NEW_FRAMES,i)[0]
    if im is None: print(f'{i} 没有成品帧'); continue
    s=f.stats(i,im,f.front_image(i,im)); n={lab[k]:v[0] for k,v in s.items()}; most.append((max(n.values()),i)); over={lab[k]:max(v[1],v[3]) for k,v in s.items() if max(v[1],v[3])>8}
    if q.帧 or max(n.values())>q.上限: hit[i]=n
    if over and i in cur: 多[i]=over
    f.native_relation.cache_clear()
print(f'{q.角色}: 查了 {len(most)} 帧 x {len(lab)} 种武器; 名单 {len(cur)} 帧; 超过 {q.上限} 格的 {sum(v>q.上限 for v,i in most)} 帧')
for i,n in hit.items(): print(' ',i,'名单内' if i in cur else '名单外',n)
print(f'前景层多盖(原版看得见的武器被人物挡住, >8 格): {len(多)} 帧; 超过 {q.上限} 的:',{i:n for i,n in 多.items() if max(n.values())>q.上限}); print('漏登记 10 格以上到上限:',sorted(i for v,i in most if 10<=v<=q.上限 and i not in hit))
if q.图 and (hit or 多):
    out=safe_out(TMP/'图'); f.FRAMES=sorted(set(cur)|set(hit)); Z=4; H=96; F=font(13); inv={v:k for k,v in lab.items()}
    def 出(L,名,字):      # L=[(帧, 武器, 格数)]
        rows=[]
        for i,k,n in L:
            im=read_frame(NEW_FRAMES,i)[0]; fr=f.front_image(i,im); b=f.compose(im,i,k,None); c1=f.compose(im,i,k,fr); f0=c1 if i in cur else b; v=[overlay.compose(source.native_world(i),i,'native',k),b if 名=='多盖' else f0,c1]
            y,x=np.where((np.asarray(b)!=np.asarray(c1)).any(-1));
            if not len(y): continue
            cy,cx=int(np.median(y)),int(np.median(x)); c=Image.new('RGB',(3*(H*Z+4),H*Z+18),(40,44,50)); d=ImageDraw.Draw(c)
            for j,(u,t) in enumerate(zip(v,字)):
                g=Image.new('RGBA',(H,H),(98,110,118,255)); g.alpha_composite(u.crop((cx-H//2,cy-H//2,cx+H//2,cy+H//2))); c.paste(g.resize((H*Z,H*Z),0).convert('RGB'),(j*(H*Z+4),18)); d.text((j*(H*Z+4)+3,1),f'{i} {lab[k]} {t} {n if j==1 else ""}',font=F,fill='white')
            rows.append(c)
        for p0 in range(0,len(rows),q.每页):
            r=rows[p0:p0+q.每页]; cw,ch=r[0].size; o=Image.new('RGB',(2*(cw+8),((len(r)+1)//2)*(ch+4))); [o.paste(c,(j%2*(cw+8),j//2*(ch+4))) for j,c in enumerate(r)]; o.save(out/f'{名}_{p0//q.每页:02d}.png'); print(rel(out/f'{名}_{p0//q.每页:02d}.png'))
    出([(i,k,n[lab[k]]) for i,n in hit.items() for k in overlay.weapons if n[lab[k]]>=10],'漏登记',('原版','现在','加前景层'))
    出(sorted(((i,inv[w],v) for i,n in 多.items() for w,v in n.items() if v>q.上限),key=lambda x:-x[2])[:2*q.每页],'多盖',('原版','不加前景层','现在'))
