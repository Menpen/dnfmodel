"""从本机 DNF 读原版: 光身子 / 默认装合成 / 默认武器各层 / 各层归属. 结果缓存到 工作区/原版/职业, 游戏文件变了自动重取. 只读游戏."""
from paths import *
import pickle,hashlib
_M={}
def cdir(J): return WORK/'原版'/J['职业']
def _packs(J):
    p=f"sprite_character_{J['class']}_{J['equipment']}"; return [p+f'_avatar_{t}.NPK' for t in sorted({l.split('/')[0] for l in J['叠层顺序']})]+[p+f"_weapon_{w['kind']}.NPK" for w in J['武器']['列表']]
def stamp(J):
    g=game(); o=[]
    for n in _packs(J):
        f=g/n
        if not f.is_file(): raise 人话(f'DNF 里缺 {n}。请确认游戏已完整更新，或 配置.json 的游戏路径没有填错。')
        s=f.stat(); o.append([n,s.st_size,int(s.st_mtime)])
    return hashlib.sha256(json.dumps([o,J['叠层顺序'],J['武器']],ensure_ascii=False).encode()).hexdigest()[:16]
def _raw(e,g):
    """一层的全部帧 [(x,y,rgba)|None]"""
    import numpy as np
    from dnf_resources import ImgArchive
    with open(g/e['npk'],'rb') as f: f.seek(e['offset']); im=ImgArchive(f.read(e['length']))
    r=[]
    for i in range(im.count):
        f=im.resolve(i)
        if f['width']<=1 and f['height']<=1: r.append(None); continue
        try: r.append((f['x'],f['y'],np.array(im.image(i).convert('RGBA'))))
        except Exception as x: r.append(None); print('读不出',e['path'].split('/')[-1],i,x)
    return r
def ensure(J):
    d=cdir(J)
    if d in _M: return d
    s=stamp(J); f=d/'版本.json'
    if not(f.is_file() and jload(f).get('stamp')==s and (d/'原版.pkl').is_file()):
        use_dnf(); from dnf_resources import read_npk; from PIL import Image; import numpy as np; import kitlink
        print(f"从本机 DNF 读取 {J['职业']} 原版（第一次或游戏更新后，约 10 秒）",flush=True); g=game(); p=f"sprite_character_{J['class']}_{J['equipment']}"; pre=f"sprite/character/{J['class']}/{J['equipment']}/"
        es={e['path']:e for e in read_npk(g/(p+'_avatar_skin.NPK'))}; B=_raw(es[pre+'avatar/'+J['素体']+'.img'],g)
        if len(B)!=J['帧数']: raise 人话(f"游戏里 {J['职业']} 有 {len(B)} 帧，资料库写的是 {J['帧数']} 帧：游戏改过骨架，这个职业的资料要重做。")
        W={}
        for w in J['武器']['列表']:
            es={e['path'].split('/')[-1][:-4]:e for e in read_npk(g/(p+f"_weapon_{w['kind']}.NPK"))}
            for l in w['layers']+([w['middle_layer']] if w.get('middle_layer') else []): W[w['kind'],l[-1]]=_raw(es[l],g)[:J['帧数']]
        src=kitlink.source(J); own=np.full((J['帧数'],500,500),-1,np.int8); (d/'frames').mkdir(parents=True,exist_ok=True)
        for i in range(J['帧数']):
            w=Image.new('RGBA',(500,500))
            for k,l in enumerate(J['叠层顺序']): a=src.layer_world(l,i); w.alpha_composite(a); own[i][np.asarray(a)[...,3]>127]=k
            a=np.array(w); a[~(src.solid(a[...,3]>0)|src._never_streak(i))]=0; Image.fromarray(a).save(d/'frames'/f'{i:04d}.png')
        np.savez_compressed(d/'归属.npz',own=own); pickle.dump(dict(body=B,weapons=W),open(d/'原版.pkl','wb')); jsave(f,dict(stamp=s,说明='从本机 DNF 临时读出，删了会自动重建，不要随包分发'))
    _M[d]=pickle.load(open(d/'原版.pkl','rb')); return d
def body(J): return _M[ensure(J)]['body']
def weapons(J): return _M[ensure(J)]['weapons']
def frames(J): return ensure(J)/'frames'
def owner(J):
    """每格最上面是第几层(叠层顺序的下标), -1 空"""
    import numpy as np
    d=ensure(J)
    if (d,'own') not in _M: _M[d,'own']=np.load(d/'归属.npz')['own']
    return _M[d,'own']
