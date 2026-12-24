"""从社区图层目录查一个职业每种部位图层的常用深度, 用来排 叠层顺序.  用法: 查深度.py 职业 目录文件夹或文件（dnfmodel 仓库里的 kb/sources/avatar_studio）
目录来自社区换装工具, 是社区资料, 不是游戏脚本; 数字越大越靠前. 同时列出游戏里有像素、但叠层顺序没用到的默认层"""
from 共用 import *
import re
from collections import Counter,defaultdict
MAP={('gunner','atequipment'):'at_gunner',('fighter','equipment'):'fighter'}
def main(a):
    if len(a)<2: raise 人话('还要给目录文件夹：dnfmodel 仓库里的 kb/sources/avatar_studio')
    J=jload(ROOT/'职业库'/a[0]/'资料.json'); f=Path(a[1]); f=f if f.is_file() else f/((MAP.get((J['class'],J['equipment'])) or ('at_' if J['equipment']=='atequipment' else '')+J['class'])+'.json'); d=json.loads(f.read_text('utf-8')); T=defaultdict(Counter)
    for v in d['layers'].values():
        for x in v:
            m=re.search(r'/('+J['前缀']+r'_[a-z]+)\d+([a-z]?\d?)\.img$',x['visual_img'],re.I)
            if m: T[x['slot'],m[2]][x['layer_order']]+=1
    D={k:c.most_common(1)[0][0] for k,c in T.items()}; key=lambda l:(l.split('/')[0],re.search(r'\d([a-z]?\d?)$',l)[1])
    print('部位 后缀: 深度(出现次数)'); [print(f'  {s:6s} {t or "-":3s}',' '.join(f'{z}({n})' for z,n in c.most_common(3))) for (s,t),c in sorted(T.items(),key=lambda q:D[q[0]]) if sum(c.values())>5]
    print('现在的叠层顺序（后→前）：'); [print('  ',l,D.get(key(l),'?')) for l in J['叠层顺序']]
    use_dnf(); from dnf_resources import read_npk; ps={l.split('/')[0] for l in J['叠层顺序']}; base={re.sub(r'[a-z]\d?$','',l) for l in J['叠层顺序'] if l.split('/')[0] not in('skin','face')}
    for t in sorted(ps):
        for e in read_npk(game()/f"sprite_character_{J['class']}_{J['equipment']}_avatar_{t}.NPK"):
            k=t+'/'+e['path'].split('/')[-1][:-4]
            if re.sub(r'[a-z]\d?$','',k) in base and k not in J['叠层顺序']: n=sum(bool(x and (x[2][...,3]>127).sum()>4) for x in origin._raw(e,game())); n and print(f'  !! 没用到的默认层 {k}：{n} 帧有像素，深度 {D.get(key(k),"?")}')
if __name__=='__main__': main(sys.argv[1:])
