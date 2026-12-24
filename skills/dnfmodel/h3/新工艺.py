"""新工艺总入口. 给 Agent 用; 出错只打印一句人话. 用法见 说明.md 或: 新工艺.cmd 帮助"""
import sys,os,subprocess,json,time
from pathlib import Path
sys.dont_write_bytecode=True
for s in(sys.stdout,sys.stderr):
    try: s.reconfigure(encoding='utf-8',errors='replace',line_buffering=True)
    except AttributeError: pass
R=Path(__file__).resolve().parent; sys.path.insert(0,str(R/'引擎'))
HELP='''新工艺：照原版动作录一遍，落成 1 倍像素，把 DNF 职业改成玩家的角色。只做离线文件，不装补丁，不碰游戏目录
写法：新工艺.cmd 命令 角色名 …

环境    判断 [--职业 名] [--json]          这台电脑录不录得动、要多久、还缺什么（只读）
        安装 [--不下模型]                  演练：下多少、占多少、放哪、多久、许可要点（不联网不写盘）
        安装 --同意 [--后台]               玩家本人同意以后才用；后台装，命令马上返回，装好第一步就能画定妆图
        安装 --进度 [--json] / --停下 / --清理缓存      装到哪了 / 先停下，已下的留着 / 删掉下到一半的
        检查 [--找] [--校验模型]           逐项检查，缺什么说怎么补
角色    职业                               有哪些职业资料
        新建 角色名 --职业 女法师 --英文 my_role
定妆    定妆画布 角色 --参考 图…            出画布、画风标尺和 清单.json；照参考图把清单填好
        定妆出图 角色 [--编号 1 2]         同时画 4 张正面（约 2–3 分钟），画完自动落格，出 候选总图 给玩家挑
              --再抽 [张数]                接着编号再画一组，不覆盖旧的
              --只写提示词                 不画图，只写提示词和附图清单，给自己能画图的 Agent 用
        选定妆 角色 编号                   玩家挑好以后登记
        定妆背面 角色 [编号] [--重画]      照选中的正面画背面，过关就自动登记；也认 --只写提示词
        定妆落格 角色 [--重做]             自己存进来的图，或要重算时用
        定妆锁定 角色 编号… / 定妆点眼 角色 编号 右,下 亮瞳RGB 深瞳RGB [--宽 2] [--采用]      手改过的图锁住；眼睛坏了才点
        （都可加 --目录 名字，另起一组不碰原来的。以前做的角色照旧能用）
动作    准备 角色 [段号…]                  控制视频、参考图、提示词、握点（带控制图）
        录制 角色 段号[:种子]…|--全部 [--后台]      断了自动续；每段最多 3 个种子；后台录，命令马上返回
              --排队                       别的角色正在录时排在后面，轮到了自动开始；继续 也能加
        暂停                               录完当前段再停，把显卡让出来
        继续 [角色] [--后台]               接着录没录完的。不写角色：只有一个没录完就录它，有好几个会列出来
        进度 [角色] [--json]               录到第几段、还要多久；每个角色做到哪了
        落格 角色 [段号:种子…|--全部]     变成 1 倍像素并出对照图。不写段号：录好还没落过的都落；--全部：都重落，选用过的段只落选用的那次
        试录 角色 段号:种子…               先录的一两段像不像：对比图、脸、动图，再报变没变灰碎、碰没碰边
        选用 角色 段号:种子[:帧,帧]…       登记每段用哪一次
        合成 角色 [--缺帧也做]             选用的段 + 修补步骤 -> 全套帧
检查    看 角色 帧号|段05|动作名|全部 [--脸|--腿|--手] [--对原版] [--武器]       截出来放大
        查帧 角色 [帧号…]                  找细缝、碎块、手没对上、突变。小修写 修补.json，这几样的写法见 手册/04
        审图 角色                          总图、全套脸部放大、叠武器图
        看过 角色 总图 脸 武器             三种都看过才许打包
        握点 角色 [--weapon all] [--前景]  手有没有握住（不写 --weapon 只查默认武器）；--前景 查全部帧、全部武器的前后遮挡
打包    打包 角色 / 回读 角色 / GIF 角色 / 预览 角色
        冻结 角色 [名字]                   给当前帧留一份底
'''
ALIAS={k:v for v,ks in {
 '检查':'检查环境 环境检查 环境 体检 doctor check','安装':'安装环境 装环境 下载模型 install','新建':'新建角色 创建角色 new','职业':'职业列表 看职业','定妆画布':'定妆 画布','定妆出图':'出定妆图 画定妆图 画正面','定妆背面':'画背面 背面 定妆画背面','定妆落格':'落格定妆','定妆点眼':'点眼 点眼睛','选定妆':'选定妆图 挑定妆',
 '准备':'准备分段 准备动作','录制':'录 开始录制 录动作','暂停':'暂停录制 停 停止 停止录制','继续':'继续录制 恢复 恢复录制','落格':'落像素 落成像素','试录':'试录对比 试录查 看试录','选用':'选种子','合成':'合并 合成帧','审图':'出审图 审核','看':'看图 看帧','查帧':'查 查问题','看过':'已看过 登记看过',
 '握点':'握点检查 检查握点 查握点','打包':'出包 导出 打包NPK','回读':'回读校验 校验','GIF':'gif 出GIF 对比GIF','预览':'预览页 出预览','进度':'看进度 查看进度 状态 status','冻结':'冻结版本 留底','判断':'分流 分流判断','帮助':'命令 用法'}.items() for k in ks.split()}
KNOWN='检查 安装 职业 新建 定妆画布 定妆出图 定妆背面 定妆落格 定妆点眼 定妆锁定 选定妆 准备 录制 暂停 继续 落格 试录 选用 合成 看 查帧 审图 看过 握点 打包 回读 GIF 预览 进度 冻结 判断 帮助'.split()
def nearest(c):
    import difflib
    n=difflib.get_close_matches(c,[*KNOWN,*ALIAS],1,.4) or [k for k in KNOWN if set(k)&set(c)][:1]
    return ALIAS.get(n[0],n[0]) if n else None
def installer(): sys.path.insert(0,str(R/'引擎/安装')); import 安装; return 安装
def ready(record):
    """这条命令要用的装齐了没有. 录制: 依赖和模型都要; 别的: 有 Python 和几个小件就行"""
    I=installer(); lack=[f.name for _,f,k in I.model_plan() if k!='齐'] if record else []
    if (I.libs_ok() if record else I.sheet_ok()) and not lack: return
    from paths import 人话
    d=I.state(); raise 人话(('录动作' if record else '这一步')+'要用的还没装齐'+(f'，缺模型 {"、".join(lack)}' if lack and I.libs_ok() else '')+'。'+(I.told(d) if d['真的'] not in('none','done') else '先看要下多少：新工艺.cmd 安装'))
def boot():
    """换到 ComfyUI 的 Python 里跑(有 numpy 等)"""
    import paths as P
    if not os.environ.get('XGY_BOOT'): ready(False)
    y=P.comfy_python()
    if Path(sys.executable).resolve()==y.resolve() or os.environ.get('XGY_BOOT'): return
    q=subprocess.Popen([str(y),'-X','utf8','-u',__file__,*sys.argv[1:]],env=dict(os.environ,XGY_BOOT='1',PYTHONDONTWRITEBYTECODE='1'))
    while True:
        try: raise SystemExit(q.wait())
        except KeyboardInterrupt: pass      # Ctrl+C 里面那个进程也收到了, 等它自己收好尾
def opt(a,k,d=None,many=False):
    if k not in a: return [] if many else d
    i=a.index(k); a.pop(i); o=[]
    while i<len(a) and not a[i].startswith('--'):
        o.append(a.pop(i))
        if not many: break
    return o if many else (o[0] if o else d)
def flag(a,k): f=k in a; [a.remove(k) for _ in range(a.count(k))]; return f
def shared():
    """没有自己素体的职业 -> {名字:{共用,别名}}"""
    from paths import ROOT,jload
    f=ROOT/'职业库/共用外观.json'; return jload(f)['职业'] if f.is_file() else {}
def clip_ids(job):
    """和“判断”用同一份可录段清单，排除只供参考的段。"""
    import judge
    return [k[:2] for k in judge.segs(job)]
def new(a):
    from paths import 人话,ROOT,jsave,jload
    job=opt(a,'--职业'); en=opt(a,'--英文'); js=sorted(x.parent.name for x in (ROOT/'职业库').glob('*/资料.json'))
    if not a: raise 人话('写上角色名：新工艺.cmd 新建 角色名 --职业 女法师 --英文 my_role')
    for n,x in shared().items():
        if job and job.lower() in [n,*x['别名']]: raise 人话(f'{n}的外观与{x["共用"]}共用，不单独做角色。改用 --职业 {x["共用"]}；做出来的补丁会同时改掉这两个职业，和已有的{x["共用"]}角色只能二选一')
    if not job: raise 人话(f'写上职业：新工艺.cmd 新建 {a[0]} --职业 女法师 --英文 my_role。有资料的职业：{"、".join(js)}')
    if job not in js: raise 人话(f'职业资料库里没有“{job}”。已有：{"、".join(js)}。没收的职业要先补资料，做法见 职业库/未补.md')
    import re
    if not en or not re.fullmatch('[a-z][a-z0-9_]{1,24}',en): raise 人话('加上 --英文 名字（小写字母、数字、下划线），用来给补丁文件命名')
    if a[0] in('原版','角色配置','打包配置') or a[0].startswith('_'): raise 人话(f'“{a[0]}”是工具自己用的文件夹名，换个角色名')
    if len(a)>1 or re.search(r'[\s\\/:*?"<>|.]',a[0]): raise 人话(f'角色名“{" ".join(a)}”不能用：不要带空格和 \\ / : * ? " < > | . 这些符号')
    from paths import ROLEDIRS,roles,rel,ENG
    if a[0] in [x.name for x in roles()]: raise 人话(f'角色“{a[0]}”已经有了，直接接着做：新工艺.cmd 进度 {a[0]}')
    d=ROLEDIRS[0]/a[0]; m=ENG/'模板/角色模板'; J=jload(ROOT/'职业库'/job/'资料.json'); names=list(dict.fromkeys(x['动作'] for x in J['动作'])); c=[n for n in names if not n.startswith('待辨认')][:8]
    jsave(d/'角色.json',dict(jload(m/'角色.json'),职业=job,包名='A_'+en,常用=c,短GIF=c)); jsave(d/'描述.json',jload(m/'描述.json')); (d/'修补.py').write_text((m/'修补.py').read_text('utf-8'),'utf-8')
    if not J.get('头心'): print(f'注意：{job} 的资料只有半份，没录过。缺握点、头心、动作描述；分段是草稿。先看 职业库/未补.md 第 6–10 条，告诉用户要多花一轮。')
    print(f'建好 {rel(d)}（{job}，{J["帧数"]} 帧，{len(clip_ids(J))} 段）。\n提醒用户：同职业共用外观的转职会一起变。下一步：新工艺.cmd 定妆画布 {a[0]}')
def jobs(a,all_):
    import record as r,ctx
    if all_: return [(no,r.SEED) for no in clip_ids(ctx.SEGS)]
    from paths import 人话
    o=[(x.split(':')[0],x.split(':')[1] if ':' in x else r.SEED) for x in a]
    if not o: raise 人话('写上段号，例如 01 02:20261223，或用 --全部')
    bad=[x for _,x in o if not str(x).isdigit()]
    if bad: raise 人话(f'种子要写数字：{bad[0]}')
    return o
def unfinished():
    """没录完、现在也没在录没在排队的角色. 只有一个就是它; 有好几个就列出来让人点名; 一个都没有返回 None"""
    import record,排队录; from paths import 人话,WORK,roles
    now=(record.running() or {}).get('角色'); wait=[n for n in 排队录.line() if n!=now]; L=[x.name for x in roles() if x.name not in(now,*wait) and record.queued(x.name)]; L.sort(key=lambda n:-(WORK/n/'录制队列.json').stat().st_mtime)
    if len(L)==1: print(f'接着录 {L[0]}，还剩 {len(record.queued(L[0]))} 段。',flush=True); return L[0]
    if L: raise 人话(f'有 {len(L)} 个角色没录完，写上接着录哪一个（最近停下的在前）：'+''.join(f'\n  新工艺.cmd 继续 {n}    还剩 {len(record.queued(n))} 段' for n in L))
    print((f'{now} 已要求暂停，录完这一段才停下。停下以后再运行 继续。' if record.FLAG.exists() else f'{now} 正在录，不用继续。') if now else '没有录到一半的，不用继续。',*([f'{"、".join(wait)} 在排队，轮到了自动开始。'] if wait else []),sep=''); return None
def takes(n,again):
    """不写段号时落哪些 -> [(段号,种子)]. 平常是录好还没落的(见 landing.done); again=全部重落, 选用过的段只落选用的那一次"""
    import ctx,landing,re; from paths import 人话
    alt=ctx.CFG.get('录像文件名',{}); L={tuple(k.split(':')) for k in alt}|{(m[1],m[2]) for d in(ctx.OUT/'录像',ctx.RD/'录像',*(ctx.p(x) for x in ctx.EXT.get('录像',[]))) if d.is_dir() for f in d.glob('*.mp4') if (m:=re.fullmatch(r'(\d\d)_s(\d+)',f.stem))}
    ids={k[:2] for k in ctx.SEGS['分段']}; A={x for x in L if x[0] in ids and ctx.asset('录像',alt.get(':'.join(x),'_s'.join(x)+'.mp4'))}; P={tuple(x.split(':')[:2]) for x in ctx.CFG['选用']}
    if not A and not P: raise 人话(f'{n} 还没有录像。先试录一两段：新工艺.cmd 录制 {n} 01')
    if again: return sorted(P|{x for x in A if x[0] not in {y[0] for y in P}})
    return sorted(x for x in A if not landing.done(*x))
def tool(f,*a): r=subprocess.run([sys.executable,'-X','utf8',str(R/'引擎/打包'/f),*a]).returncode; return r
def progress(a):
    """录制、安装、每个角色做到哪了"""
    import record; from paths import WORK,ROOT,jload,C,roles,role_dir,p as P
    js=flag(a,'--json'); n=a[0] if a else None; I=installer(); d=I.state(); out=[]
    if n: role_dir(n)
    busy=record.running(); now=record.status(n if n or not busy else busy['角色'],show=not js)
    if not js:
        if busy and n and busy['角色']!=n: print(f'显卡正在录 {busy["角色"]}')
        if d['真的'] not in('none','done'): print(I.told(d))
    ext=C.get('外部数据',{})
    for x in roles():
        if n and x.name!=n: continue
        c=jload(x/'角色.json'); J=jload(ROOT/'职业库'/c['职业']/'资料.json'); w=WORK/x.name; q=w/'录制队列.json'
        segs=jload(x/'分段.json') if (x/'分段.json').is_file() else J
        ids=set(clip_ids(segs))
        videos=[w/'录像',x/'录像',*(P(y) for y in ext.get(x.name,{}).get('录像',[]))]
        rec=({f.name[:2] for b in videos if b.is_dir() for f in b.glob('*_s*.mp4')}|{k[:2] for k in c.get('录像文件名',{})})&ids
        fr=len(list((w/'帧').glob('[0-9]*.png'))); o=sorted(f.name for f in (w/'成品').glob('*.NPK')); wait=len(jload(q)) if q.is_file() else 0
        out.append(dict(name=x.name,job=c['职业'],clips_recorded=len(rec),clips_total=len(ids),clips_chosen=len({y.split(':')[0] for y in c['选用']}&ids),clips_queued=wait,frames=fr,frames_total=J['帧数'],npk=o))
        if not js: print(f'{x.name}（{c["职业"]}）：录像 {len(rec)}/{len(ids)} 段，已选用 {out[-1]["clips_chosen"]} 段，成品帧 {fr}/{J["帧数"]}'+(f'，排队 {wait} 段' if wait else '')+(f'，已打包 {"、".join(o)}' if o else ''))
    if js: print(json.dumps(dict(ok=True,recording=now,install=I.brief(d) if d['真的']!='none' else None,roles=out),ensure_ascii=False))
    elif not out: print('还没有角色。新建：新工艺.cmd 新建 角色名 --职业 女法师 --英文 my_role')
    return 0
def main():
    a=sys.argv[1:]; c=a.pop(0) if a else '帮助'; c=ALIAS.get(c,ALIAS.get(c.lower(),c))
    if c in('帮助','--帮助','-h','--help','help'): print(HELP.replace('新工艺.cmd',os.environ.get('XGY_SAY') or '新工艺.cmd')); return 0
    from paths import 人话,WORK,ROOT,jload,jsave,role_dir,rel
    if c=='检查': import doctor; return doctor.main(a)
    if c=='安装': return installer().main(a)
    if c=='新建': return new(a)
    if c=='判断': import judge; return judge.main(a)
    if c=='职业':
        for f in sorted((ROOT/'职业库').glob('*/资料.json')):
            J=jload(f); lack=[k for k in('职业','帧数','动作','握点') if not J.get(k)]
            if lack: print(f'{f.parent.name}：未完成（资料还缺 {"、".join(lack)}）'); continue
            print(f'{J["职业"]}：{J["帧数"]} 帧，{len(J["动作"])} 小段，录制分段 {len(clip_ids(J)) or "未做"}，握点 {sum(1 for x in J["握点"].values() if x.get("grip"))} 帧')
        for n,x in shared().items(): print(f'{n}：外观与{x["共用"]}共用，不单独做角色（给{x["共用"]}做的补丁会同时改掉{n}，反过来也一样；按客户端文件查的，没进游戏确认）')
        print('其余职业见 职业库/未补.md'); return 0
    if c=='进度': return progress(a)
    if c=='暂停':
        import record,排队录; w=排队录.stop(); w=f'排着队的 {"、".join(w)} 也停了，要录时运行：新工艺.cmd 继续 角色 --排队' if w else ''
        if not record.running(): (WORK/'暂停.flag').unlink(missing_ok=True); print(w or '现在没有在录制，显卡没被占用，不用暂停。'); return 0
        (WORK/'暂停.flag').write_text('1'); print('已要求暂停：录完当前这段（几分钟）就停，把显卡让出来。看进度：新工艺.cmd 进度'+(w and '\n'+w)); return 0
    if c not in KNOWN: g=nearest(c); raise 人话(f'没有“{c}”这个命令。'+(f'你是不是要：新工艺.cmd {g}？' if g and g!='帮助' else '')+'看全部命令：新工艺.cmd 帮助')
    if c=='继续':
        a.sort(key=lambda x:x.startswith('--'))      # 角色名写在 --后台 后面也认
        if not a or a[0].startswith('--'):
            n=unfinished()
            if not n: return 0
            a=[n,*a]; sys.argv[1:]=[c,*a]      # 换 Python 重跑(boot)时名字已经定了
    if not a or a[0].startswith('--'): raise 人话(f'命令后面先写角色名：新工艺.cmd {c} 角色名')
    n=a.pop(0); role_dir(n); os.environ['XGY_ROLE']=n; back=c in('录制','继续') and flag(a,'--后台')
    if c in('录制','继续') and not os.environ.get('XGY_BOOT'): ready(True)
    boot()
    if c.startswith('定妆') or c=='选定妆':
        import refsheet as f; d=opt(a,'--目录')
        if d: f.D=f.OUT/d
        v=f.ver() if any((f.D/x).is_file() for x in('定妆.json','提示词_1.txt','候选_1.png')) else 3      # 新目录都走新写法, 旧目录照旧
        if v==3 and c!='定妆画布' and not (f.D/'定妆.json').is_file(): raise 人话(f'先出画布和清单：新工艺.cmd 定妆画布 {n} --参考 图')
        if c in('定妆画布','定妆出图','定妆背面') and v==3:
            import refsheet3 as g; r=opt(a,'--参考',many=True); w=opt(a,'--编号',many=True); t=flag(a,'--只写提示词'); m='--再抽' in a; k=opt(a,'--再抽') or '4'
            if c=='定妆画布': g.canvas(r)
            elif c=='定妆背面': g.back(a[0] if a and a[0].isdigit() else w[0] if w else None,flag(a,'--重画'),t,r)
            else: g.draw(r,w,max(1,min(8,int(k))) if m and k.isdigit() else None,t)
        elif c=='定妆背面': raise 人话('这个目录是以前的写法，正背面一起画：用 定妆出图')
        elif c=='定妆画布':
            if v==1: raise 人话(f'这个目录是最早的写法做的，不改它。按新写法重来：新工艺.cmd 定妆画布 {n} --目录 新定妆')
            import refsheet2 as g; b=opt(a,'--底图',many=True); g.canvas(b if len(b)==2 else None)
        elif c=='定妆出图':
            r=opt(a,'--参考',many=True); w=opt(a,'--编号',many=True)
            if v==2: import refsheet2 as g; g.draw(r,w,('正面',) if flag(a,'--只正面') else ('正面','背面'))
            else: f.draw(r,w)
        if c=='定妆落格': f.landall(flag(a,'--重做'),flag(a,'--覆盖定稿'))
        if c=='定妆锁定': k=flag(a,'--覆盖定稿'); f.lock(a or ['1'],force=k)
        if c=='定妆点眼':
            import refsheet2 as g; from paths import 人话
            ok=flag(a,'--采用'); wd=int(opt(a,'--宽','1'))
            try: x,y=map(int,a[1].split(',')); q=[tuple(map(int,k.split(','))) for k in a[2:4]]; assert len(q)==2
            except (IndexError,ValueError,AssertionError): raise 人话('写法：定妆点眼 角色 编号 右,下 亮瞳R,G,B 深瞳R,G,B（右,下=近眼瞳在裁边图里的格，从 0 数）')
            g.eye(a[0],x,y,*q,宽=wd,采用=ok)
        if c=='选定妆':
            k=flag(a,'--覆盖定稿')
            if not a: raise 人话(f'写上玩家挑的编号：新工艺.cmd 选定妆 {n} 2')
            f.pick(a[0],k)
        return 0
    if c=='准备': import control; control.main(a); return 0
    if c in('录制','继续'):
        import record as r; r.NAME=n
        if flag(a,'--排队'): import 排队录; ag=flag(a,'--重录'); al=flag(a,'--全部'); return 排队录.main(*(() if c=='继续' else(jobs(a,al),ag)))
        if c=='继续': return r.resume(back)
        ag=flag(a,'--重录'); al=flag(a,'--全部'); return (r.background if back else r.main)(jobs(a,al),ag)
    if c=='落格':
        import landing as l; al=flag(a,'--全部'); q=jobs(a,False) if a else takes(n,al)
        if not q: print(f'录好的都落过格了。要重落：新工艺.cmd 落格 {n} 段号:种子，或 --全部'); return 0
        if not a: print(f'要落 {len(q)} 段：'+' '.join(':'.join(x) for x in q),flush=True)
        bad=[]
        for no,s in q:
            try: l.one(no,s)
            except 人话 as e:      # 一段不行不耽误别的
                if len(q)==1: raise
                bad.append(f'{no}:{s}'); print(e,flush=True)
        if bad: raise 人话(f'{len(bad)} 段没落成：{" ".join(bad)}，原因在上面。其余 {len(q)-len(bad)} 段落好了。')
        print('打开审图看：姿势、左右腿、手、朝向。满意就：新工艺.cmd 选用 '+n+' 段号:种子'); return 0
    if c=='选用':
        import ctx; f=ctx.RD/'角色.json'; j=jload(f); jobs([':'.join(x.split(':')[:2]) for x in a],False)
        for x in a:
            t=x.split(':'); x=x if len(t)>1 else x+':20261222'; t=x.split(':'); ctx.seg(t[0])
            if len(t)<3: j['选用']=[y for y in j['选用'] if y.split(':')[0]!=t[0]]
            j['选用'].append(x)
        jsave(f,j); print('已登记：',' '.join(j['选用'])); return 0
    if c=='合成': import merge; merge.save(merge.build('--缺帧也做' in a)); print('下一步：新工艺.cmd 审图 '+n); return 0
    if c=='试录': import 试录; 试录.main(a); return 0
    if c=='看': import 看图; 看图.main(a); return 0
    if c=='查帧': import 查帧; 查帧.main(a); return 0
    if c=='审图': import sheets; sheets.main(a); return 0
    if c=='看过': import sheets; sheets.seen(a); return 0
    if c=='冻结':
        import ctx,merge,shutil; d=ctx.OUT/(a[0] if a else '冻结_'+ctx.CFG['版本'])
        if d.exists(): raise 人话(f'{rel(d)} 已经有了，换个名字，不覆盖旧的底。')
        shutil.copytree(ctx.OUT/'帧',d); shutil.copyfile(ctx.RD/'角色.json',d/'角色.json'); print(f'已留底：{rel(d)}，帧指纹 {merge.frames_id()}'); return 0
    if c=='握点': return tool('check_grip.py',*a)
    if c=='打包':
        import sheets; sheets.gate(); r=tool('front.py','--gate')
        if r: print('没有打包。'); return r
        r=tool('build_npk.py') or tool('build_npk.py','--front'); print('打包和回读都通过。没有安装，也没有实机验证。' if not r else '打包没通过，看上面的说明。'); return r
    if c=='回读': return tool('build_npk.py','--reread')
    if c=='GIF': return tool('build_gif.py','--front',*a)
    if c=='预览': return tool('build_page.py',*a)
if __name__=='__main__':
    try: raise SystemExit(main() or 0)
    except KeyboardInterrupt: raise SystemExit('已中断。录制可以用 继续 接着做。')
    except SystemExit: raise
    except Exception as e:
        import traceback,tempfile
        try:
            from paths import WORK,HOME; f=WORK/'最近的错误.txt' if HOME.is_dir() else Path(tempfile.gettempdir())/'dnfmodel_最近的错误.txt'      # 数据文件夹还没建时不为了记错误去建它
            f.parent.mkdir(parents=True,exist_ok=True); f.write_text(traceback.format_exc(),'utf-8'); w=str(f)
        except Exception: w='（记录也没写成）'
        if isinstance(e,PermissionError): m=f'写不了 {e.filename or "文件"}：可能正被别的程序打开，也可能没有写权限。是 Agent 的沙箱拦住的话，让玩家允许它写这个位置，再试一次'
        elif isinstance(e,MemoryError): m='内存不够，关掉一些程序再试'
        elif isinstance(e,OSError) and (getattr(e,'winerror',0)==112 or e.errno==28): m='硬盘满了，先清理空间'
        else: m=f'程序出了意外（{type(e).__name__}：{e}）'
        raise SystemExit(f'✗ {m}。详细记录：{w}')
