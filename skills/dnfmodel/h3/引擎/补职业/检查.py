"""查一个职业的 资料.json 齐不齐.  用法: 检查.py 职业.  只查得出漏和错位, 查不出“看着不对”, 总图仍要自己看"""
from 共用 import *
import 远侧
def check(J):
    D=J.J; bad=[]; warn=[]; n=J.N; seg=[i for s in D['分段'].values() if not s.get('只供参考') for i in s['帧']]; use={int(k):v for k,v in D['沿用'].items()}
    from collections import Counter
    c=Counter(seg)+Counter(use.keys()); bad+=[f'文件 {i} 出现 {c[i]} 次（分段+沿用应正好 1 次）' for i in range(n) if c[i]!=1]; bad+=[f'文件 {i} 超出帧数' for i in c if not 0<=i<n]
    act=Counter(i for a in D['动作'] for i in range(a['起'],a['止']+1)); bad+=[f'动作名里文件 {i} 出现 {act[i]} 次' for i in range(n) if act[i]!=1]
    smear={int(k) for k in D.get('残影帧起笔',{})}; M=lambda i:J.素体(i)[...,3]>0
    for i,(j,dx,dy) in use.items():
        if j not in seg: bad.append(f'沿用 {i}←{j}：来源不在分段里')
        d=int((np.roll(M(j),(dy or 0,dx or 0),(0,1))^M(i)).sum())
        if i not in smear and d>0: warn.append(f'沿用 {i}←{j} 素体轮廓差 {d} 格')
    ns=远侧.载入(J) if (J.f.parent/'原版修正.py').is_file() else {}; body=ns.get('body',lambda i:np.pad(J.素体(i),((100,100),(100,100),(0,0))))
    for k,s in D['分段'].items():
        if not 2<=len(s['帧'])<=10: bad.append(f'{k} 有 {len(s["帧"])} 个姿势（要 2–10）')
        t=D['动作描述'].get(k,'');
        if len(t)<80: bad.append(f'{k} 没有动作描述')
        if not t.isascii(): bad.append(f'{k} 的描述里有非英文字符')
        w,h=s.get('窗口') or D['窗口'];
        if (w|h)%8: bad.append(f'{k} 窗口不是 8 的倍数')
        for i in s['帧']:
            b=bb(body(i)[...,3]>0)
            if b[2]-b[0]+17>w or b[3]-b[1]+15>h: bad.append(f'{k} 文件 {i} 素体 {b[2]-b[0]}×{b[3]-b[1]} 放不进 {w}×{h}')
            if s.get('循环') and (not ns.get('far') or ns['far'](i) is None): bad.append(f'{k} 文件 {i} 没标远侧肢体')
    bad+=[f'多余的动作描述 {k}' for k in D['动作描述'] if k not in D['分段']]
    for i in range(n):
        h=D['头心'].get(str(i)); m=np.pad(J.原版(i)[...,3]>0,100)
        if not h: bad.append(f'文件 {i} 没有头心')
        elif not m[h[1]-4:h[1]+5,h[0]-4:h[0]+5].any(): bad.append(f'文件 {i} 头心 {h} 不在人身上')
        g=D['握点'].get(str(i))
        if g is None: bad.append(f'文件 {i} 没有握点登记'); continue
        see=any((J.武器层(w,l,i)[...,3]>127).sum()>8 for w in [J.武器()['kind']] for l in J.武器全层(J.武器())); P=g.get('grip'); P=[] if not P else P if isinstance(P[0],list) else [P]
        if see and not P:      # 离手:1 = 武器飞出手或背在背上; held False + 备注 = 握点.py 的“无”. 都只提示
            if g.get('离手'): warn.append(f'文件 {i} 有武器像素却没有握点（标了离手，看图确认）')
            elif not(g.get('held') is False and g.get('备注')): bad.append(f'文件 {i} 有武器像素却没有握点')
        if P and not see: warn.append(f'文件 {i} 没有武器像素却有握点')
        b=N.binary_dilation(J.素体(i)[...,3]>0,iterations=3)
        for x,y in P:
            if not b[y,x]: bad.append(f'文件 {i} 握点 {x},{y} 不在素体上')
        if P and len(P)!=len(g.get('手',[])): bad.append(f'文件 {i} 握点和左右手个数不同')
    est=sum(bool(g.get('estimated')) for g in D['握点'].values()); print(f'{J.名}：{n} 帧，{len(D["分段"])} 段（{len(seg)} 帧录制）+ 沿用 {len(use)}（其中残影 {len(smear)}）；握点 {sum(bool(g.get("grip")) for g in D["握点"].values())} 帧，含估算 {est}')
    [print('  注意',x) for x in warn]; [print('  !!',x) for x in bad]; print('通过' if not bad else f'{len(bad)} 处要改'); return not bad
if __name__=='__main__': sys.exit(0 if check(职业(sys.argv[1])) else 1)
