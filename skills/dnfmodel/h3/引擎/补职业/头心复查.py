"""只看指定帧的头心或握点附近(比 看 更紧凑, 头心绿; 右手红 左手黄 估算蓝).  用法: 头心复查.py 职业 [帧] [--握点] [--估] [--倍 3]   上排素体, 下排原版(握点时是带武器). 没有点的帧不出"""
from 共用 import *
握='--握点' in sys.argv; z=int(sys.argv[sys.argv.index('--倍')+1]) if '--倍' in sys.argv else 3; J=职业(sys.argv[1]); f=sys.argv[2] if len(sys.argv)>2 and not sys.argv[2].startswith('--') else ''; o=jload(J.out/('握点.json' if 握 else '头心.json')); ids=[i for i in 帧号(f,J.N) if o[str(i)] and ('--估' not in sys.argv or '估' in sum(map(list,o[str(i)]),[]))]
点=lambda i:[(p[0],p[1]) for p in o[str(i)]] if 握 else [(o[str(i)][0]-100,o[str(i)][1]-100)]
def 心(i): p=点(i); return sum(q[0] for q in p)//len(p),sum(q[1] for q in p)//len(p)
w=52 if 握 else 44; h=44 if 握 else 40; 源=(J.素体,J.带武器) if 握 else (J.素体,J.原版); n=196
for k in range(0,len(ids),n): g=ids[k:k+n]; print(rel(格图(g,lambda i:[(q(i),心(i)[0]-w//2,心(i)[1]-h//2) for q in 源],w,h,z,14 if not 握 else 12,J.out/f"{'握点' if 握 else '头心'}_复查{k//n or ''}.png",点=lambda i,r:[(x,y,(0,200,0)) for x,y in 点(i)] if not 握 else [(p[0],p[1],(0,120,255) if '估' in p[3:] else (255,0,0) if p[2]=='右' else (255,235,0)) for p in o[str(i)]])))
