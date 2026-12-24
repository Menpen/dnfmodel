"""补职业资料的公共部分. 不需要先有角色. 坐标: 握点用 500 画布(游戏世界坐标), 头心用 700 画布(= 500 坐标 + 100), 和 资料.json 一致.
图都写到 工作区/补职业/<职业>/, 只读游戏, 不进成品."""
import sys,os
from pathlib import Path
sys.dont_write_bytecode=True; os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
for s in(sys.stdout,sys.stderr): s.reconfigure(encoding='utf-8',errors='replace',line_buffering=True)
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from paths import *
import numpy as np, origin
from PIL import Image,ImageDraw,ImageFont
from scipy import ndimage as N
BG=(98,110,118)
def font(z):
    for f in('msyh.ttc','simhei.ttf'):
        try: return ImageFont.truetype(f,z)
        except OSError: pass
    return ImageFont.load_default(z)
class 职业:
    def __init__(s,名):
        s.名=名; s.f=ROOT/'职业库'/名/'资料.json'
        if not s.f.is_file(): raise 人话(f'没有 {rel(s.f)}，先写身份、叠层、武器三项（见 职业库/补职业_做法.md 第 1 步）')
        s.J=jload(s.f); s.N=s.J['帧数']; s.out=WORK/'补职业'/名; s.out.mkdir(parents=True,exist_ok=True); s.d=origin.ensure(s.J); s._b=origin.body(s.J); s._w=origin.weapons(s.J); s._o={}
    def _put(s,f,p=0):
        o=np.zeros((500+2*p,500+2*p,4),np.uint8)
        if f is not None:      # 长武器会伸出 500 画布, 出界的部分裁掉
            x,y,a=f; x+=p; y+=p; H,W=o.shape[:2]; X,Y=max(x,0),max(y,0); a=a[Y-y:Y-y+max(H-Y,0),X-x:X-x+max(W-X,0)]
            if a.size: o[Y:Y+a.shape[0],X:X+a.shape[1]]=a
        return o
    def 素体(s,i): return s._put(s._b[i])
    def 原版(s,i): return np.array(Image.open(origin.frames(s.J)/f'{i:04d}.png').convert('RGBA'))
    def 武器层(s,k,l,i):
        """l=层名(推荐)或末位字母. 引擎的缓存按末位字母存, 苦无、妖影弓(…d1 …d2 …c1)会撞名, 这时按层名直接从游戏读"""
        if len(l)>1:
            e=[x[-1] for w in s.J['武器']['列表'] if w['kind']==k for x in s.武器全层(w)]
            if e.count(l[-1])>1:
                if (k,l) not in s._o:
                    use_dnf(); from dnf_resources import read_npk; g=game(); f=g/f"sprite_character_{s.J['class']}_{s.J['equipment']}_weapon_{k}.NPK"; s._o[k,l]=origin._raw(next(x for x in read_npk(f) if x['path'].split('/')[-1]==l+'.img'),g)[:s.N]
                return s._put(s._o[k,l][i])
            l=l[-1]
        return s._put(s._w[k,l][i])
    def 武器全层(s,w): return list(dict.fromkeys(w['layers']+([w['middle_layer']] if w.get('middle_layer') else [])))
    def 武器(s,k=None): k=k or s.J['武器']['默认']; return next(w for w in s.J['武器']['列表'] if w['kind']==k)
    def 归属(s,i): return origin.owner(s.J)[i]
    def 层(s,名子): return [k for k,l in enumerate(s.J['叠层顺序']) if 名子 in l]
    def 带武器(s,i,k=None,淡=0):
        """和打包工具同一套叠法; 淡=1 时人物变淡, 只突出武器"""
        import kitlink
        if not hasattr(s,'ov'): s.ov=kitlink.pack(s.J)[2]
        return np.array(s.ov.compose(Image.fromarray(s.原版(i)),i,'native',k or s.ov.default))
    def 存(s): jsave(s.f,s.J)
def 帧号(t,n):
    """'0-3,7,10-12' -> 列表; 空 = 全部"""
    if not t: return list(range(n))
    o=[]
    for x in str(t).split(','): a,_,b=x.partition('-'); o+=range(int(a),int(b or a)+1)
    return o
def bb(m): ys,xs=np.where(m); return int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1
def 格图(ids,cells,w,h,z,每行,路径,尺=0,点=None,字=None):
    """cells(i)->[(500 图, 左上x, 左上y)…]. 尺=N: 每 N 格画一条坐标线, 照着读坐标. 点(i,r)->[(x,y,颜色)]"""
    F=font(13); k=len(cells(ids[0])); H=k*(h*z+3)+20; S=Image.new('RGB',(每行*(w*z+5),-(-len(ids)//每行)*H),BG); d=ImageDraw.Draw(S)
    for j,i in enumerate(ids):
        X,Y=j%每行*(w*z+5),j//每行*H; d.text((X+3,Y),f'{i}'+(' '+字(i) if 字 else ''),font=F,fill=(255,255,0))
        for r,(q,x,y) in enumerate(cells(i)):
            oy=Y+20+r*(h*z+3); t=Image.fromarray(q).crop((x,y,x+w,y+h)).resize((w*z,h*z),0); ImageDraw.Draw(S).rectangle((X,oy,X+w*z-1,oy+h*z-1),fill=(128,134,140)); S.paste(t,(X,oy),t)
            if 尺:
                for u in range(-(-x//尺)*尺,x+w,尺): d.line((X+(u-x)*z,oy,X+(u-x)*z,oy+h*z),fill=(70,90,150) if u%(尺*2) else (40,60,200)); d.text((X+(u-x)*z+1,oy),str(u),font=font(11),fill=(230,240,255))
                for v in range(-(-y//尺)*尺,y+h,尺): d.line((X,oy+(v-y)*z,X+w*z,oy+(v-y)*z),fill=(70,90,150) if v%(尺*2) else (40,60,200)); d.text((X+1,oy+(v-y)*z),str(v),font=font(11),fill=(230,240,255))
            for px,py,c in (点(i,r) if 点 else []): a,b=X+(px-x)*z+z//2,oy+(py-y)*z+z//2; R=max(5,z*2); d.ellipse((a-R,b-R,a+R,b+R),outline=c,width=2); d.point((a,b),fill=c); d.line((a-3,b,a+3,b),fill=c); d.line((a,b-3,a,b+3),fill=c)
    路径=Path(路径); 路径.parent.mkdir(parents=True,exist_ok=True); S.save(路径); return 路径
