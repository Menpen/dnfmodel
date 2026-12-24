"""新职业第一步: 按规格写出 资料.json 的 身份/叠层/武器.  用法: 起稿.py 规格.json    已有 资料.json 时不覆盖(加 --只改身份 才更新这几项, 其余保留)
规格: {"职业":"男鬼剑","class":"swordman","equipment":"equipment","前缀":"sm","层":["skin/sm_body0000","coat/sm_coat0000a",…顺序随意],"默认":"katana",
       "武器"每项可再加第 5 个 {层名:深度}: 弓这类多层武器里所有会被人物挡住的层; 第 6 个 {层名:深度}: 比前景载体(1800)还靠前、但压在头发或前层衣服下面的武器层(枪锚的 e), 只影响原版侧预览; "中层":中层武器的深度(默认 1350)
       "武器":[["katana","太刀",["katana0000b","katana0000c"]],["匕首类","名",[后层,前层],中层]],"通用叠法":false,"后层":650,"待机帧":0,"站立帧":[a,b]}
叠层顺序 按下面的深度表排(社区图层目录里各职业通用的数字). 帧数取默认素体"""
from 共用 import *
import re
Z=dict(x.split(':') for x in 'skin:0 capk:88 faceb:260 faceh:270 neckk:290 capd:300 haird:400 coatd:500 neckd:545 neckh:550 coatm:672 capb:700 caph:750 hairb:800 beltd:850 belth:851 coatb:900 coath:925 neckb:1000 beltb:1100 shoesd:1130 pantsd:1150 pantsh:1151 shoesb:1200 pantsb:1300 shoesa:1400 pantsa:1500 pantsg:1501 shoesf:1610 belta:1700 coata:1800 coatg:1850 necka:1900 facec:1925 beltc:1950 beltg:1951 beltf:1952 coatx:1960 facex:1962 neckz:1963 neckx:1975 haira:2000 capa:2100 capg:2125 neckc:2200 coatc:2300 hairc:2400 capc:2500 facea:2700 faceg:2750 necke:2793 belte:2804 capf:2810 hairf:2820 neckf:2840 coatf:2850'.split())
def 深(l): t,b=l.split('/'); k=t+('' if t=='skin' else re.search(r'\d([a-z]?\d?)$',b)[1]); assert k in Z,f'深度表里没有 {k}'; return int(Z[k])
def main(a):
    q=jload(Path(a[0])); f=ROOT/'职业库'/q['职业']/'资料.json'; J=jload(f) if f.is_file() else None
    if J and '--只改身份' not in a: raise 人话(f'已有 {rel(f)}，不覆盖')
    L=sorted(q['层'],key=深); use_dnf(); from dnf_resources import read_npk
    es={e['path'].split('/')[-1][:-4]:e for e in read_npk(game()/f"sprite_character_{q['class']}_{q['equipment']}_avatar_skin.NPK")}; n=len(origin._raw(es[L[0].split('/')[1]],game()))
    below=lambda z:[l for l in L if 深(l)<z][-1]; W=[dict(kind=w[0],label=w[1],layers=w[2],**({'middle_layer':w[3]} if len(w)>3 and w[3] else {}),**({'后方各层':{k:below(z) for k,z in w[4].items()}} if len(w)>4 else {}),**({'原版插在':{k:below(z) for k,z in w[5].items()}} if len(w)>5 else {})) for w in q['武器']]
    T=lambda *t:[l for l in L if l.split('/')[0] in t]; D=J or {}; H=lambda l:re.search(r'\d([a-z]?\d?)$',l)[1]
    D.update({'职业':q['职业'],'class':q['class'],'equipment':q['equipment'],'帧数':n,'素体':L[0],'前缀':q['前缀'],'叠层顺序':L,'人物层':[L[0]]+[l for l in T('pants') if H(l) in 'ab']+T('shoes')+[l for l in T('coat') if H(l)!='d'],'衣物层':T('coat')+[l for l in T('pants') if H(l)=='a']+[l for l in T('hair') if H(l)=='a'],
       '站立帧':q.get('站立帧',[0,0]),'前景载体':next(l for l in L if re.match(r'coat/.*\da$',l)),'武器':dict(默认=q['默认'],列表=W,后层插在=below(q.get('后层',650)),说明=q.get('武器说明','按社区图层目录的深度插入，没进游戏验证'))})
    if any(len(w)>3 and w[3] for w in q['武器']): D['武器']['中层插在']=below(q.get('中层',1350))
    if q.get('通用叠法'): D['武器']['通用叠法']=True
    D['待机帧']=q.get('待机帧',0)
    for k,v in {'动作':[],'握点':{},'窗口':[128,160],'头心':{},'分段':{},'动作描述':{},'沿用':{},'推测':[]}.items(): D.setdefault(k,v)
    f.parent.mkdir(exist_ok=True); jsave(f,D); print('写好',rel(f),n,'帧'); [print('  ',深(l),l) for l in L]
if __name__=='__main__': main(sys.argv[1:])
