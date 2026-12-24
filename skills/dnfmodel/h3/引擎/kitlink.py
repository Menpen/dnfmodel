"""把 职业库资料 + 角色设定 写成打包工具(kit)认识的格式, 再载入 kit"""
from paths import *
_S={}
def _load(J,ident,extra,root):
    d=root/'design'/ident; layers=J['武器']
    df=next(w for w in layers['列表'] if w['kind']==layers['默认'])
    patch={'title':extra.get('title',J['职业']),'version':1,'class':J['class'],'equipment':J['equipment'],'frames':J['帧数'],'materials':'_','npk_stem':extra.get('stem','A_new'),'body':J['素体'],'composite_order':J['叠层顺序'],'figure_layers':J['人物层'],'cover_layers':J['衣物层'],'standing_frames':J['站立帧'],
           'weapon':{'kind':df['kind'],'label':df['label'],'layers':df['layers']},'grips_per_frame':1,'review_frames':extra.get('grips') or {str(i):{'grip':None} for i in range(J['帧数'])}}
    prev={'schema':1,'label':'原版装备','default_weapon':layers['默认'],'weapons':layers['列表'],'native_weapon_b_after_layer':layers['后层插在'],'note':layers.get('说明','')}
    if layers.get('中层插在'): prev['native_weapon_x_after_layer']=layers['中层插在']
    if layers.get('通用叠法'): prev['overlay_only']=True
    jsave(d/'patch.json',patch); jsave(d/'clips.json',dict(clips=[{'name':c['小段'],'action':c['动作'],'start':c['起'],'end':c['止']} for c in J['动作']])); jsave(d/'workbench/character_preview.json',prev)
    os.environ['DNFMODEL_HOME']=str(root); os.environ['PATCH_ID']=ident; game(); use_dnf()
    from kit import config,source; from character_preview import load
    if config.P is None or config.P.id!=ident: raise 人话('同一次运行里只能处理一个角色')
    return config.P,source,load
def source(J):
    if 'P' not in _S: pack(J)
    return _S['source']
def pack(J,**extra):
    """返回 (P, source, overlay)"""
    if 'P' not in _S:
        root=WORK/'打包配置'; ident=os.environ.get('XGY_ROLE') or '_职业_'+J['职业']; P,s,load=_load(J,ident,extra or _role_extra(J),root); from functools import lru_cache
        s.layer_world=lru_cache(maxsize=64)(s.layer_world); P.composites=WORK/'原版'/J['职业']/'frames'; _S.update(P=P,source=s,overlay=load(P.id,root,P,s))
    return _S['P'],_S['source'],_S['overlay']
def _role_extra(J):
    n=os.environ.get('XGY_ROLE'); g=J.get('握点') or {}
    if n:
        c=jload(role_dir(n)/'角色.json'); f=role_dir(n)/'握点.json'; g={**g,**(jload(f) if f.is_file() else {})}; return dict(title=n,stem=c['包名'],grips={str(i):g.get(str(i),{'grip':None}) for i in range(J['帧数'])})
    return dict(grips={str(i):g.get(str(i),{'grip':None}) for i in range(J['帧数'])})
