"""World-space review. Compare the unarmed bodies, without changing any pixels or normalizing each pose."""
from __future__ import annotations

import hashlib
from pathlib import Path
import numpy as np
from PIL import Image

from . import matte, portrait, support
from .common import UserError, emit, env


def _read_frames(ctx, ids):
    result = [{}, {}]
    for i in sorted(ids):
        if i-1 not in ctx.have:
            continue
        for bank, side in zip(result, ('orig', 'new')):
            im = ctx.image(side, i-1)
            if im is not None:
                bank[i] = np.asarray(im)
    return result


def _signature(im):
    rgb = im[..., :3][im[..., 3] > 127].astype(float)
    if not len(rgb):
        return None
    bins = np.bincount(((rgb[:,0]//32)*64+(rgb[:,1]//32)*8+rgb[:,2]//32).astype(int),minlength=512)
    return bins / len(rgb), float(np.mean(np.max(rgb,axis=1)<65)), float(rgb.mean())


def _distance(a,b):
    return float(abs(a[0]-b[0]).sum()*.5)


def style_delta(before, after):
    """Same pose before and after a local repair. A new hairstyle/pose can legitimately change these."""
    a,b = _signature(before), _signature(after)
    if a is None or b is None:
        return dict(state='no_data')
    tv = _distance(a,b)
    tone, dark = b[2]-a[2], b[1]-a[1]
    return dict(state='review' if tv>.22 or abs(tone)>10 or abs(dark)>.10 else 'measured',
                palette=round(tv,4), luma_delta=round(tone,2), dark_delta=round(dark,4))


class Inspector:
    """One per motion analysis. Cross-group measurements explicitly retain their frame dependencies."""
    def __init__(self, ctx):
        self.ctx = ctx
        self.cls = ctx.motion.role_of(ctx.data)
        self.n = int(ctx.data.get('frames') or 0)
        self.cache = {}
        self.records = matte.placements(env.WORK, ctx.design)

    def group(self, name, slots, rule, original):
        ctx = self.ctx
        fs = [s+1 for s in slots]
        wanted = set(fs)
        for lo,hi in support.blocks(self.cls,self.n):
            if any(lo<=i<=hi for i in fs):
                wanted.update(range(lo,hi+1))
        ids = tuple(sorted(wanted))
        orig, new = _read_frames(ctx, ids)
        if ids not in self.cache:
            self.cache[ids] = support.analyze(self.cls,self.n,orig,new)
        feet = self.cache[ids]
        head = portrait.analyze(fs, orig, new, [r.get('face') or r.get('head_at') for r in original],
                                [r.get('torso_abs') or r.get('torso_at') for r in original], rule['family'], rule['loop'])
        matte_rows = matte.series({i-1:new[i] for i in fs if i in new},self.records,{s:ctx.sha(s) for s in slots})
        relevant = lambda item: bool(set(item['frames']).intersection(fs))
        groups = [b for b in feet['measurements']['groups'] if relevant(b)]
        missing = [r for r in feet['measurements']['missing'] if relevant(r)]
        extra = [dict(x) for x in feet['findings'] if relevant(x)] + head['findings']
        for slot,item in matte_rows.items():
            if not item['review']:
                continue
            points = item['points']
            where = '、'.join('(%s,%s)'%(p['x'],p['y']) for p in points[:4])
            extra.append(dict(check='matte', frames=[slot+1], label='实心灰边或发隙',
                              expected='核对外轮廓和发缝是否夹带灰底，保留金属反光及细发丝',
                              actual=f"第 {slot+1} 帧有 {len(points)} 处候选，如 {where}，依据 {item['source']}",
                              fix='深浅底与空手对照源稿，逐点判断，不能按颜色整圈删除。',severity='suggest'))
        states = {}
        if groups or missing:
            states['support_parts'] = 'no_data' if missing else 'pass'
        if head['measurements']['pairs']:
            for region in ['face','torso']:
                valid = all(p[region]['state']=='matched' for p in head['measurements']['pairs'])
                states[region+'_tracking'] = 'pass' if valid else 'no_data'
        states['matte'] = 'pass' if len(matte_rows)==len(slots) else 'no_data'
        for f in extra:
            f.update(action=name,confidence='medium' if f['severity']=='problem' else 'low',suggestion=f.pop('fix'))
            states[f['check']] = 'flag'
            if f['check'].startswith('support_'):
                states['support_parts'] = 'flag'
        dependencies = {str(i-1):ctx.sha(i-1) for i in wanted.difference(fs)}
        return (dict(support=groups,missing=missing,portrait=head['measurements'],matte={str(k+1):v for k,v in matte_rows.items()},
                     turn=[i for i in feet['measurements']['turns'] if i in fs]),extra,states,dependencies)


def scan(project, before=None):
    """Scan assets in slot order across all group boundaries, including pose and style changes after repair."""
    from .motion import Context
    ctx = Context(project)
    count = int(ctx.data.get('frames') or 0)
    if not count:
        raise UserError('缺少职业总帧数。')
    if before is not None and not Path(before).is_dir():
        raise UserError('请给出修订前完整原生帧目录。')
    prior = {}
    for action,slots in ctx.groups.items():
        for s in slots:
            prior.setdefault(s,[]).append(action)
    rows, missing, changed, transitions = [], [], [], []
    bounds, prev = [], None
    digest = hashlib.sha256()
    for s in range(count):
        row = dict(frame=s+1, actions=prior.get(s,[]))
        rows.append(row)
        old = ctx.image('orig',s)
        new = ctx.image('new',s) if s in ctx.have else None
        if old is None or new is None or old.getbbox() is None or new.getbbox() is None:
            missing.append(s+1)
            row['state']='no_data'
            prev=None
            continue
        raw = np.asarray(new)
        body, patch = old.getbbox(), new.getbbox()
        bounds.extend([body,patch])
        row.update(state='measured',sha=ctx.sha(s),original_box=body,box=patch,
                   height_ratio=round((patch[3]-patch[1])/max(1,body[3]-body[1]),3),
                   bottom_delta=patch[3]-body[3])
        digest.update(f"{s}:{row['sha']}\n".encode())
        if before is not None:
            path = Path(before)/f'{s:04d}.png'
            if not path.is_file():
                raise UserError(f'修前目录缺第 {s+1} 帧，无法断言其余帧未变。')
            with Image.open(path) as im:
                base=np.asarray(im.convert('RGBA'))
            if base.shape != raw.shape:
                raise UserError(f'修前第 {s+1} 帧不是同一画布。')
            diff=np.any(base!=raw,axis=2)
            if diff.any():
                changed.append(s+1)
                row.update(before=style_delta(base,raw),changed_pixels=int(diff.sum()))
        cur = _signature(np.asarray(old)),_signature(raw)
        if prev and all(x is not None for x in (*prev,*cur)):
            gap = _distance(prev[1],cur[1])-_distance(prev[0],cur[0])
            row['palette_excess']=round(gap,4)
            row['boundary']=row['actions']!=rows[-2]['actions']
            if gap>.18:
                transitions.append([s,s+1])
        prev=cur
    box = [int(fn(v[j] for v in bounds)) for j,fn in enumerate([min,min,max,max])] if bounds else None
    errors=[r['frame'] for r in rows if len(r['actions'])!=1]
    return dict(project=project,frames=count,missing=missing,unassigned_or_duplicate=errors,body_union=box,
                covered=not errors and not missing,changed=changed if before else None,
                review_frames=sorted(set(k for i in changed for k in (i-1,i,i+1) if 1<=k<=count)),
                style_review=[r['frame'] for r in rows if r.get('before',{}).get('state')=='review'],
                palette_transitions=transitions,frame_digest=digest.hexdigest(),rows=rows,
                route='/review#p='+ctx.row['id']+'&play=all',
                note='以素材序号检查全程。外框含衣物，仅供取景。相邻颜色差是复核线索。请另跑 motion，逐组看循环和原装备，缺帧不算通过。')


def cmd(a):
    report=scan(a.project,a.before)
    emit(report,a.json,f"全程 {report['frames']} 帧，缺 {len(report['missing'])}，分组覆盖异常 {len(report['unassigned_or_duplicate'])}，"
         f"相邻色差候选 {len(report['palette_transitions'])}，修前后风格候选 {report['style_review']}。\n"
         + report['route'] + '\n' + report['note'])
    return 0 if report['covered'] else 2


def register(add):
    p=add('continuity',cmd,'核查整套原版与补丁的覆盖、位置与跨组色差，支持与修订前目录逐帧比对')
    p.add_argument('project')
    p.add_argument('--before',help='修订前 native_frames 目录或快照内对应目录')
    return p
