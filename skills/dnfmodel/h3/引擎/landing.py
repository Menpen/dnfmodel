"""落格: 一段录像 -> 每个姿势一帧 1 倍像素. 结果 工作区/角色/落格/{段}_s{种子}.pkl 和审图. 可反复跑, 不改录像"""
from land import *
def role():
    c=CFG['落格']; b,o,f=hook('body',B_),hook('ofull',O_),hook('far'); R=Role(NAME,b,o,pal(),far=f,holds=[tuple(h) for h in c.get('静止组',JOB.get('静止组',[]))],hips={int(k):v for k,v in JOB.get('胯点',{}).items()},headh=c['头高'],hairlen=c['发长'],rule=bool(c.get('头部规则',1)),hair=hook('hair'))
    R.retime=c.get('重新对时',1); R.sole=bool(c.get('鞋底对齐',0)); R.topmax=c.get('头顶外扩上限',16); R.legcol=hook('legcol'); R.modest=c.get('查胯部肤色',0); R.eye=hook('eye'); return R
def recording(no,s):
    alt=CFG.get('录像文件名',{}).get(f'{no}:{s}',f'{no}_s{s}.mp4'); f=asset('录像',alt)
    if not f: raise 人话(f'没有 {NAME} {no} 段种子 {s} 的录像。先运行：新工艺.cmd 录制 {NAME} {no}:{s}')
    return f
def task_of(no,s):
    """这份录像是照哪份任务录的: 录的时候就存在录像旁边. 以后改了窗口重新准备, 旧录像照旧按它自己的落. 以前的录像没有存, 用现在的任务"""
    f=recording(no,s).with_suffix('.json'); d=jload(f) if f.is_file() else {}; return d if 'org' in d else task(seg(no))
def fits(no,s,m):
    """早先的录像没存自己的任务, 录完又改过窗口的话, 和现在的任务对不上"""
    c=av.open(str(recording(no,s))); v=c.streams.video[0]; w,h,z=v.width,v.height,m['z']; c.close()
    if (w,h)!=(m['w']*z,m['h']*z): raise 人话(f'{seg(no)} 种子 {s} 的录像是按 {w//z}×{h//z} 的窗口录的，任务文件现在是 {m["w"]}×{m["h"]}：录完以后改过窗口。换个没用过的种子重录这一段；要留着旧录像，就把窗口（取景留边）改回去，再运行：新工艺.cmd 准备 {NAME} {no}')
def done(no,s):
    """这份录像落好的结果; 没落过, 或者录像、做法变了, 返回 None"""
    f=OUT/'落格'/f'{no}_s{s}.pkl'; d=pickle.load(open(f,'rb')) if f.is_file() else {}; return d if d and d.get('录像')==file_id(recording(no,s)) and d.get('做法')==recipe() else None
def recipe():
    """落格做法的记号, 和结果存在一起: 开关、定妆色板或角色钩子变了, 合成时会自动重落. 用不到新开关的老角色是 None, 只认录像"""
    import calib,hashlib; c=CFG['落格']; f=RD/'钩子.py'
    return hashlib.sha256(json.dumps([calib.VER,c,calib.FLAT],sort_keys=True,ensure_ascii=False).encode()+pal().tobytes()+(f.read_bytes() if f.is_file() else b'')).hexdigest()[:12] if '校色' in c or '灰底同色' in c else None
_told=[]
def greyish():
    """定妆里有不少颜色和录像的灰底差不多, 又没开“灰底同色”时提醒一次. 量过二十几个角色: 真抠出洞的都在 2% 以上"""
    import land
    if _told or GREY or land.mask2 is not land.MASK0: return
    _told.append(1); c=np.concatenate([a[a[...,3]>0][:,:3].astype(int) for a in(sheet(t) for t in('正面','背面') if sheet_file(t))]); q=100*((np.abs(c-128).max(1)<=26)&(c.max(1)-c.min(1)<=16)).mean()
    if q>=2: print(f'  注意：定妆有 {q:.0f}% 的颜色和录像的灰底很像。对照图里衣服上要是有洞，在 角色.json 的“落格”里加 "灰底同色":1 再落一次')
def one(no,s,quiet=False):
    import calib; k=seg(no); m=task_of(no,s); r=role(); f=recording(no,s); (OUT/'落格').mkdir(parents=True,exist_ok=True)
    fits(no,s,m); greyish()
    if calib.ON and calib.own(): print(f'  {k} 这个角色的钩子自己管收色，引擎不再校色')
    elif calib.ON:
        r.cal,t=calib.fit(f,m); print(f'  {k} 校色：{t}')
        if calib.FLAT.get('归块'): import flat; r.quant=flat.quant()
    ids,o,B,off,st=land(r,m,str(f)); j=judge(r,o,B,ids,m,st); p,raw,lg=finish(r,m,ids,o,B,heads(r,ids,m))
    if not quiet:
        print(f'== {k} 种子{s}  贴合中位',round(float(np.median([x["贴合"] for x in j])),3),' 自动检查过',sum(not x['毛病'] for x in j),'/',len(j),' 整体位移',off,' 重新对时',r.tc)
        for x in j:
            if x['毛病']: print('   要看图：文件',x['帧'],x['毛病'])
    view(r,m,ids,p,j,OUT/'落格'/f'审图_{k}_s{s}.png'); f=OUT/'落格'/f'{no}_s{s}.pkl'; t=f.with_suffix('.tmp'); pickle.dump(dict(ids=ids,p=p,raw=raw,r=j,录像=file_id(recording(no,s)),**({'做法':recipe()} if recipe() else {})),open(t,'wb')); os.replace(t,f); return p
def file_id(f): import hashlib; return hashlib.sha256(Path(f).read_bytes()).hexdigest()[:16]
