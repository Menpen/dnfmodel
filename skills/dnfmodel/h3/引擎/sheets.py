"""审图: 总图(上原版下新版) / 全套脸部放大 / 全套叠武器. 三种都要看过才许打包"""
from ctx import *
import merge
D=OUT/'审图'; MARK=D/'看过.json'; KINDS=('总图','脸','武器')
def cur(i): f=OUT/f'帧/{i:04d}.png'; return rd(f) if f.is_file() else None
def nat(i): return rd(origin.frames(JOB)/f'{i:04d}.png')
def pages(ids,n): return [ids[k:k+n] for k in range(0,len(ids),n)]
def clear(k): D.mkdir(parents=True,exist_ok=True); [f.unlink() for f in D.glob(k+'_*.png')]
def grid(name,ids,cells,w,h,z,per,rows):
    """cells(i)->[(图500, 左上x, 左上y)]"""
    out=[]; F=font(16)
    for n,g in enumerate(pages(ids,per*rows)):
        k=len(cells(g[0])); H=k*(h*z+2)+22; S=Image.new('RGB',(per*(w*z+4),-(-len(g)//per)*H),(98,110,118)); d=ImageDraw.Draw(S)
        for j,i in enumerate(g):
            X,Y=j%per*(w*z+4),j//per*H; d.text((X+4,Y+1),f'第{i+1}帧（{i:04d}）',font=F,fill=(255,255,0))
            for r,(q,x,y,*full) in enumerate(cells(i)):
                if q is None: d.text((X+4,Y+40+r*h*z),'缺帧',font=F,fill=(255,120,110)); continue
                t=Image.fromarray(q) if full else Image.fromarray(q).crop((x,y,x+w,y+h)).resize((w*z,h*z),0); S.paste(t,(X,Y+22+r*(h*z+2)),t)
        f=D/f'{name}_{n+1:02d}.png'; S.save(f); out.append(f)
    return out
def total(ids):
    def c(i):
        q=nat(i); b=bb(q[...,3]>0); x,y=(b[0]+b[2])//2-75,b[3]+6-155; return [(q,x,y),(cur(i),x,y)]
    clear('总图'); return grid('总图',ids,c,150,155,2,8,3)
def faces(ids):
    def c(i):
        if i in HDV: x,y=HDV[i][0]-100,HDV[i][1]-100
        else:      # 没登记头心: 截大一倍(缩成 3 倍), 保证脸不出界
            b=bb(cur(i)[...,3]>0); x,y=(b[0]+b[2])//2,b[1]+30; big.append(i) if i not in big else 0; q=np.array(Image.fromarray(cur(i)).crop((x-44,y-44,x+44,y+44)).resize((264,264),0)); return [(q,0,0,1)]
        return [(cur(i),x-22,y-22)]
    big=[]; clear('脸'); o=grid('脸',ids,c,44,44,6,9,5)
    if big: print(f'  {len(big)} 帧没登记头心，脸只放大 3 倍：{big[:12]}{"…" if len(big)>12 else ""}。要 6 倍就在职业库 资料.json 的“看图头心”里补坐标')
    return o
def weapons(ids):
    sys.path.insert(0,str(ENG/'打包')); import front as f; from common import overlay,read_frame,OUT as _
    k=overlay.default
    def c(i):
        a=Image.fromarray(nat(i)); q=cur(i); b=a.getbbox(); x,y=(b[0]+b[2])//2-80,b[3]+10-160; o=[(np.array(overlay.compose(a,i,'native',k)),x,y)]
        if q is None: return o+[(None,x,y)]
        m=Image.fromarray(q); return o+[(np.array(f.compose(m,i,k,f.front_image(i,m))),x,y)]
    has=[i for i in ids if any(overlay.weapon_layer(k,n,i).getbbox() for n in overlay.weapons[k]['layers'])]; clear('武器'); return grid('武器',has,c,160,170,2,8,3)
def main(a):
    ids=[i for i in range(NF) if cur(i) is not None]
    if not ids: raise 人话(f'{NAME} 还没有成品帧。先运行：新工艺.cmd 合成 {NAME}')
    L=dict(总图=total(ids),脸=faces(ids),武器=weapons(ids)); s=merge.frames_id(); jsave(D/'审图清单.json',dict(帧指纹=s,图={k:[f.name for f in v] for k,v in L.items()}))
    for k,v in L.items(): print(f'{k}：{len(v)} 张  {rel(D)}/{k}_01.png …')
    print('每一张都要打开看。脸部图专查：眼睛位置、脸上黑点；武器图专查：手有没有握住、武器前后。\n看完并处理好问题后：新工艺.cmd 看过 '+NAME+' 总图 脸 武器')
def seen(a):
    ks=[x for x in a if x in KINDS]
    if not ks: raise 人话('写明看过哪几种：总图 脸 武器')
    s=merge.frames_id(); L=jload(D/'审图清单.json') if (D/'审图清单.json').is_file() else {}
    if L.get('帧指纹')!=s: raise 人话(f'帧在出审图之后又改过，看的不是最新的。先重新运行：新工艺.cmd 审图 {NAME}')
    m=jload(MARK) if MARK.is_file() else {}; m={k:v for k,v in m.items() if v==s}; m.update({k:s for k in ks}); jsave(MARK,m); r=[k for k in KINDS if k not in m]; print('已记下。'+(f'还差：{"、".join(r)}' if r else '三种都看过，可以打包'))
def gate():
    s=merge.frames_id(); m=jload(MARK) if MARK.is_file() else {}; r=[k for k in KINDS if m.get(k)!=s]
    if r: raise 人话(f'打包前必须看过当前这一版的：{"、".join(r)}。先 新工艺.cmd 审图 {NAME}，逐张看完再 新工艺.cmd 看过 {NAME} {" ".join(r)}')
if __name__=='__main__': main([])
