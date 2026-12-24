"""给 Skill 用的分流判断: 显卡够不够、职业资料全不全、环境和模型齐不齐、已有哪些角色. 只读, 不建文件夹, 只用标准库, 不碰游戏.
--json 的字段(schema 1, 只增不改):
  gpu    verdict ok/untested/insufficient, text 给玩家看的话, name, vram_gb, ram_gb, driver, tier 档位, tested 是否实测, time{clips 几段, clip_seconds [少,多], total_minutes [少,多], text}
  fixes  能修的问题 [{problem, fix, blocking}], blocking = 录动作之前必须处理. 这些都不算“不够”
  job    这个职业的资料, status ready/partial/none/unknown, name 资料库里的叫法, note 和别的职业共用外观时要告诉玩家的话      jobs 全部职业
  setup  ready 全部装好, sheet_ready 能画定妆图了, comfyui 环境装好, missing_models, download_gb 还要下, disk_gb 装好占, need_free_gb 要空出, free_gb, minutes_100m 100M 宽带要几分钟, place 放在哪, consented 玩家已经同意过这份许可, install 安装进度(没装过是 null)
  roles  已有的角色"""
from paths import *
import mem
def libs(): return {f.parent.name:jload(f) for f in sorted((ROOT/'职业库').glob('*/资料.json'))}
def names():
    """职业的各种叫法(ROLES), 和比较叫法的办法(_key). 只从那个文件里取这两样, 不整个导入: 它要用 PIL, 而判断在什么都没装的电脑上也要能跑"""
    import ast,re,unicodedata; f=ENG/'dnf/character_catalog.py'; t=ast.parse(f.read_text('utf-8')); g=dict(re=re,unicodedata=unicodedata)
    t.body=[x for x in t.body if getattr(x,'name','')=='_key' or isinstance(x,ast.Assign) and getattr(x.targets[0],'id','')=='ROLES']; exec(compile(t,str(f),'exec'),g); return g['ROLES'],g['_key']
def match(name):
    """职业叫法 -> (资料库里的名字 或 None, 正式名)"""
    R,key=names(); L=libs(); k=key(name)
    for ident,(full,_,al) in R.items():
        if k in map(key,[ident,full,*al.split()]):
            cls,eq=ident.removesuffix('_at'),'atequipment' if ident.endswith('_at') else 'equipment'
            return next((n for n,j in L.items() if (j['class'],j['equipment'])==(cls,eq)),None),full
    return next(((n,n) for n in L if key(n)==k),(None,None))
def segs(j): return [k for k,v in j.get('分段',{}).items() if not v.get('只供参考')]
def lacks(j):
    """还缺哪几样. 握点只看每帧有没有登记: 武器一直飘着、手里不握的职业一个点都没有也是齐的"""
    o=[t for t,ok in(('录制分段',j.get('分段')),('动作描述',j.get('动作描述')),('头部位置',j.get('头心')),('握点',len(j.get('握点',{}))>=j.get('帧数',1)),('武器层',j.get('武器',{}).get('列表'))) if not ok]
    miss=[k for k in segs(j) if not j.get('动作描述',{}).get(k)]
    if miss and '动作描述' not in o: o.append(f'{len(miss)} 段的动作描述')
    return o
def job(name):
    _,key=names(); S=jload(ROOT/'职业库/共用外观.json')['职业']; w=next((k for k,x in S.items() if key(name) in map(key,[k,*x['别名']])),None); n,full=match(S[w]['共用'] if w else name)
    if not full: return dict(asked=name,name=None,status='unknown',missing=[],note=None,text=f'没认出职业“{name}”。写总职业名，分男女，例如“女枪手”')
    if not n: return dict(asked=name,name=full,status='none',missing=['全部'],note=None,text=f'{full}的动作资料还没整理')
    j=libs()[n]; m=lacks(j); t=f'{w}和{n}在游戏里用的是同一份外观，补丁会同时改掉这两个职业' if w else None; return dict(asked=name,name=n,status='partial' if m else 'ready',missing=m,clips=len(segs(j)),note=t,text=f'{n}的动作资料'+('缺'+'、'.join(m) if m else '齐全')+(f'。{t}' if t else ''))
def result(name=None):
    j=job(name) if name else None; g=mem.report((j or {}).get('clips')); n=(j or {}).get('clips') or 27; c,s=g['卡'],g['每段秒']; fix=[dict(problem=x['问题'],fix=x['怎么修'],blocking=x['先修']) for x in g['能修']]
    sys.path.insert(0,str(ENG/'安装')); import 安装 as I
    q=I.plan(); lack=[f.name for _,f,k in I.model_plan() if k!='齐']; d=I.state(); r=[]; L=libs()
    if g['结论']!='不够' and q['差']: fix.append(dict(problem=I.lacking(q),fix='清出空间，或换到别的盘：dnfmodel craft --set 新的文件夹',blocking=True))
    if len(str(HOME))>180: fix.append(dict(problem=f'数据文件夹的路径太长（{len(str(HOME))} 个字）',fix='换个短一点的位置：dnfmodel craft --set 新的文件夹',blocking=True))
    for x in roles():
        k=jload(x/'角色.json'); r.append(dict(name=x.name,job=k['职业'],version=k['版本'],frames=len(list((WORK/x.name/'帧').glob('[0-9]*.png'))),total=L.get(k['职业'],{}).get('帧数')))
    ok=I.libs_ok() and bool(core(False)); return dict(ok=True,schema=1,
        gpu=dict(verdict={'够':'ok','未实测':'untested','不够':'insufficient'}[g['结论']],text=g['文字'],name=mem.short(c.名) if c else None,vram_gb=round(c.显存,1) if c else 0,ram_gb=round(g['内存'],1),driver=(c.驱动 or None) if c else None,tier=g['档']['名'] if g['档'] and g['结论']!='不够' else None,tested=g['实测'],
            time=dict(clips=n,clip_seconds=[round(x) for x in s] if s else None,total_minutes=[round(n*x/60) for x in s] if s else None,text=mem.eta((j or {}).get('clips'),s) if s or g['结论']!='不够' else None)),
        fixes=fix,job=j,jobs={k:('partial' if lacks(x) else 'ready') for k,x in L.items()},
        setup=dict(ready=ok and not lack,sheet_ready=I.sheet_ok(),comfyui=ok,missing_models=lack,download_gb=round(q['下载']/1e9,1),disk_gb=round(q['占用']/1e9,1),need_free_gb=round(sum(x[1]+5e9 for x in q['盘'] if x[1])/1e9),free_gb=round(q['盘'][0][2]/1e9),minutes_100m=I.wait(q['下载'],100) if q['下载'] else 0,place=str(HOME),consented=I.consented(),install=I.brief(d) if d['真的']!='none' else None),roles=r)
def main(a):
    n=a[a.index('--职业')+1] if '--职业' in a[:-1] else None; o=result(n)
    if '--json' in a: print(json.dumps(o,ensure_ascii=False)); return 0
    s=o['setup']; print(o['gpu']['text'],*(f'能修：{x["problem"]}。{x["fix"]}。' for x in o['fixes']),sep='\n')
    if o['gpu']['verdict']!='insufficient': print('要用的都装好了。' if s['ready'] else s['install']['text'] if s['install'] and s['install']['status']!='done' else f'还要下载约 {s["download_gb"]}GB，放在 {s["place"]}。先看清楚：新工艺.cmd 安装')
    print(o['job']['text'] if n else '资料齐全的职业：'+'、'.join(k for k,x in o['jobs'].items() if x=='ready')); return 0
