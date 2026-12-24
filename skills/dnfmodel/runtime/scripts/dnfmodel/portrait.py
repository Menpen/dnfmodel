"""Local portrait and torso checks on native, unarmed RGBA frames.

Track texture independently of complexion. Bright components only give optional
eye-line, jaw and paired ornament candidates. Nothing here certifies anatomy.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi


def _crop(im, xy, radius):
    x, y = (int(round(v)) for v in xy)
    if min(x, y, im.shape[1]-1-x, im.shape[0]-1-y) < radius:
        return None
    return im[y-radius:y+radius+1, x-radius:x+radius+1].astype(np.float32)


def _grey(a):
    # Include silhouette contrast without reading RGB in transparent pixels.
    alpha = a[..., 3] / 255
    return (a[..., 0]*.3 + a[..., 1]*.5 + a[..., 2]*.2)*alpha + 128*(1-alpha)


def _components(mask):
    labels, _ = ndi.label(mask, np.ones((3, 3)))
    for k, (ys, xs) in enumerate(ndi.find_objects(labels), 1):
        area = labels[ys, xs] == k
        if area.sum() >= 7:
            y, x = np.nonzero(area)
            yield x+xs.start, y+ys.start


def _detail(im, point, lean):
    """Find compact light areas *below* a dark stroke, and isolated highlights above it."""
    radius = 26
    a = _crop(im, point, radius)
    if a is None:
        return None
    x0, y0 = [int(round(v))-radius for v in point]
    R, G, B, A = a.transpose(2, 0, 1)
    warm = (A > 128) & (R > 185) & (G > 157) & (B > 125) & (R-B > 16)
    grey = _grey(a)
    choices = []
    for x, y in _components(warm):
        left, top = int(x.min()), int(y.min())
        w, h = int(np.ptp(x))+1, int(np.ptp(y))+1
        if not (3 <= w <= 11 and 3 <= h <= 9 and len(x) <= 55 and
                abs(x.mean()-radius) <= 14 and radius-5 <= top <= radius+15):
            continue
        # A pitched profile shifts the near eye toward the leading edge.
        start = left if lean else left-2
        ink = np.maximum(90-grey[top-3:top, start:start+5], 0)
        strength = float(ink.sum())
        if strength < 70:
            continue
        score = (min(strength, 260)/90 - abs(top-radius-4)*.11
                 - abs(x.mean()-radius)*.16 - abs(w-6)*.25 - abs(h-5)*.3)
        iy, ix = np.indices(ink.shape)
        eye_x = start + float((ink*ix).sum()/strength)
        eye_y = top-3 + float((ink*iy).sum()/strength)
        relaxed = (A > 128) & (R > 142) & (G > 120) & (B > 88) & (R-B > 13)
        visible = relaxed[top:top+h, left-2:left+w+2].sum(axis=1).max()
        detail = dict(eye=[round(eye_x+x0, 1), round(eye_y+y0, 1)],
                      ink_width=int((ink > 0).sum(axis=1).max()), ink_dark=int((ink > 25).sum()),
                      jaw=[left+x0, top+y0, w, h], area=len(x), relaxed_width=int(visible),
                      chin=[round(float(x[y == y.max()].mean())+x0, 1), int(y.max())+y0],
                      eye_to_chin=round(float(y.max())-eye_y, 1))
        choices.append((score, detail))
    if not choices:
        return None
    detail = max(choices, key=lambda item: item[0])[1]
    ex, ey = detail['eye']
    spots = []
    for x, y in _components((A > 128) & (R > 140) & (G > 134) & (B > 124)):
        cx, cy = round(float(x.mean())+x0, 1), round(float(y.mean())+y0, 1)
        if (ey-19 <= cy <= ey-7 and np.ptp(x) < 10 and np.ptp(y) < 12
                and 3 <= abs(cx-ex) <= 16):
            spots.append((len(x), [cx, cy]))
    left = max((p for p in spots if p[1][0] < ex), default=None)
    right = max((p for p in spots if p[1][0] > ex), default=None)
    if left and right and abs(left[1][1]-right[1][1]) <= 4:
        detail.update(ornaments=[left[1], right[1]], span=round(right[1][0]-left[1][0], 1))
    return detail


def _track(first, second, a, b, r=9, search=8):
    """Integer translation from a template. A flat or clipped window cannot vote."""
    one = _crop(first, a, r)
    two = _crop(second, b, r+search)
    if (one is None or two is None or (one[..., 3] > 128).mean() < .35 or
            (two[..., 3] > 128).sum() < .35 * one.shape[0] * one.shape[1]):
        return None
    src, dst = _grey(one), _grey(two)
    src -= src.mean()
    if src.std() < 12:
        return None
    windows = np.lib.stride_tricks.sliding_window_view(dst, src.shape)
    # Dot products of zero-mean template and each candidate, normalized by local contrast.
    denom = (src.std()*src.size) * np.maximum(windows.std(axis=(-2, -1)), 1)
    scores = np.einsum('ij,xyij->xy', src, windows) / denom
    y, x = map(int, np.unravel_index(scores.argmax(), scores.shape))
    corr = float(scores[y, x])
    mirrored = float((np.einsum('ij,xyij->xy', src[:, ::-1], windows) / denom).max())
    dx, dy = x-search, y-search
    delta = [round(b[0])-round(a[0])+dx, round(b[1])-round(a[1])+dy]
    t = two[y:y+src.shape[0], x:x+src.shape[1]]
    return dict(delta=delta, corr=round(corr, 3), mirror=round(mirrored, 3),
                limit=max(abs(dx), abs(dy)) == search), one, t


def _diff(a, b):
    return [round(float(y-x), 1) for x, y in zip(a, b)]


def _norm(values):
    return max(abs(v) for v in values)


def _tone(a, b):
    """Signed per-channel and luma change in shared opaque pixels; dark rim separately."""
    mask = (a[..., 3] > 128) & (b[..., 3] > 128)
    if mask.sum() < 45:
        return None
    diff = (b[..., :3]-a[..., :3])[mask]
    rgb = np.median(diff, axis=0)
    luma = _grey(b)-_grey(a)
    rim = mask.copy()
    for im in (a, b):
        rim &= ~ndi.binary_erosion(im[..., 3] > 128, border_value=1)
    return dict(rgb=[round(float(c), 1) for c in rgb],
                brightness=round(float(np.median(luma[mask])), 1),
                outline=round(float(np.median(luma[rim])), 1) if rim.sum() >= 10 else None,
                aligned_mae=round(float(np.abs(diff).mean()), 1))


def _scale(a, b):
    """Test whether aligned texture fits a radial scale better than pure translation."""
    x, y = _grey(a), _grey(b)
    center = x.shape[0]//2
    grid = np.indices((2*center-3,)*2) - (center-2)
    coords = center + grid[:, None] * np.array([.8, .9, 1., 1.1, 1.2])[None, :, None, None]
    trials = ndi.map_coordinates(y, coords, order=1)
    trials -= trials.mean(axis=(1, 2), keepdims=True)
    src = x[2:-2, 2:-2]
    src = src - src.mean()
    scores = (trials*src).mean(axis=(1, 2)) / (max(src.std(), 1)*np.maximum(trials.std(axis=(1, 2)), 1))
    idx = int(np.argmax(scores))
    return dict(percent=80+10*idx, gain=round(float(scores[idx]-scores[2]), 3),
                fit=round(float(scores[idx]), 3))


def _compare(orig, new, i, j, a, b):
    if a is None or b is None or any(img.get(k) is None for img in (orig, new) for k in (i, j)):
        return dict(state='no_data')
    ref = _track(orig[i], orig[j], a, b, search=3)
    patch = _track(new[i], new[j], a, b)
    if not ref or not patch:
        return dict(state='no_texture')
    base, change = ref[0], patch[0]
    out = dict(original=base, patch=change, residual=_diff(base['delta'], change['delta']))
    if any(t['mirror'] > t['corr']+.07 for t in (base, change)):
        return dict(out, state='turn')
    if (base['corr'] < .62 or base['limit'] or change['limit']
            or _norm(_diff(_diff(a, b), base['delta'])) > 1.5):
        return dict(out, state='uncertain')
    # Resizing can align just one side of a face, lowering the translation
    # score. Test the reference motion separately before discarding this pair.
    if change['corr'] < .7 and base['corr'] > .86:
        at = [round(c)+v for c, v in zip(a, base['delta'])]
        size = _scale(patch[1], _crop(new[j], at, 9))
        if size['fit'] > .83 and size['gain'] > .15 and size['fit'] > change['corr']+.17:
            base['scale'] = _scale(*ref[1:])
            change['scale'] = size
            return dict(out, state='scale_only')
    if change['corr'] < .56:
        return dict(out, state='uncertain')
    for track, one, two in (ref, patch):
        track.update(tone=_tone(one, two), scale=_scale(one, two))
    return dict(out, state='matched')


def _style(ref, patch):
    if ref is None or patch is None:
        return None
    for key, name, limit in [('brightness', '亮度', 15), ('outline', '边缘亮度', 24)]:
        x, y = ref[key], patch[key]
        if x is not None and y is not None and abs(y) >= limit and abs(y)-abs(x) >= limit*.8:
            return name, x, y
    if _norm(patch['rgb']) >= 24 and _norm(patch['rgb'])-_norm(ref['rgb']) >= 18:
        return 'RGB中位差', ref['rgb'], patch['rgb']


def _eye_track(rows, new):
    """Follow one eye-region template without accumulating drift or reselecting a hat."""
    first = rows[0]
    if not first['candidate']:
        return
    anchor = [round(c)+1 for c in first['candidate']['eye']]
    for row in rows:
        im = new.get(row['frame'])
        if row['face'] is None or im is None:
            continue
        at = [round(c+v) for c, v in zip(anchor, _diff(first['face'], row['face']))]
        m = _track(new[first['frame']], im, anchor, at, r=5, search=10)
        if not m or m[0]['corr'] < .7 or m[0]['limit'] or m[0]['mirror'] > m[0]['corr']:
            continue
        center = [c+v for c, v in zip(anchor, m[0]['delta'])]
        row['eye_window'] = dict(center=center, corr=m[0]['corr'])
        if row['candidate'] and _norm(_diff(row['candidate']['eye'], center)) > 3:
            row['candidate'] = None


def analyze(frames, orig, new, faces, torsos, family, loop):
    """Compare adjacent player frame numbers, only closing the loop when explicitly known.

    Coordinates are in native pixels, +x right and +y down. Only 'matched'
    pairs have comparable movement, scale and colour. 'scale_only' has an
    independent fit at the original displacement. Missing eye candidates and
    other pair states require visual inspection, even without findings.
    """
    rows, pairs, findings = [], [], []
    result = dict(measurements=dict(frames=rows, pairs=pairs), findings=findings)
    if family not in ('idle', 'battle_idle', 'walk', 'run', 'standard', 'hover') or len(frames) < 2:
        return result
    for k, i in enumerate(frames):
        face = faces[k] if faces is not None and k < len(faces) else None
        torso = torsos[k] if torsos is not None and k < len(torsos) else None
        lean = torso is not None and face is not None and face[0]-torso[0] > 6
        row = dict(frame=i, face=face, torso=torso, candidate=None, original_candidate=None)
        if new.get(i) is not None and face is not None:
            row['candidate'] = _detail(new[i], face, lean)
            if orig.get(i) is not None:
                row['original_candidate'] = _detail(orig[i], face, lean)
        rows.append(row)

    _eye_track(rows, new)
    for k in range(len(frames) if loop else len(frames)-1):
        a, b = rows[k], rows[(k+1) % len(rows)]
        i, j = a['frame'], b['frame']
        pair = dict(frames=[i, j], seam=k == len(frames)-1)
        pairs.append(pair)

        def flag(check, label, expected, actual, fix):
            findings.append(dict(check=check, frames=[i, j], label=label, expected=expected,
                                 actual=actual, severity='suggest', fix=fix))

        for region, label, key in [('face', '头部', 'portrait'), ('torso', '躯干', 'torso')]:
            data = pair[region] = _compare(orig, new, i, j, a[region], b[region])
            if data['state'] not in ('matched', 'scale_only'):
                continue
            ref, patch = data['original'], data['patch']
            if family == 'standard' and (ref['corr'] < .88 or _norm(ref['delta']) > 2):
                data['state'] = 'pose_change'
                continue
            x, y = ref['scale'], patch['scale']
            if abs(y['percent']-100) == 20 and y['gain'] > .1 and y['fit'] > .77 and x['gain'] < .04:
                flag(key+'_shape', label+'局部比例变化', f"原版纹理比例估计 {x['percent']}%",
                     f"补丁平移后局部拟合 {y['percent']}%，相关提高 {y['gain']}",
                     "核对同朝向的轮廓、五官或衣领。局部透视也会改变比例，勿机械缩放。")
            if data['state'] == 'scale_only':
                continue
            tone = _style(ref['tone'], patch['tone'])
            if tone and patch['corr'] >= .78:
                name, before, after = tone
                flag(key+'_tone', label+name+'跳变', f"原版对齐后{name}变化 {before}",
                     f"补丁共同可见区{name}变化 {after}", "核对邻帧受光、配色和边线，保留真实遮挡。")

            residual = _norm(data['residual'])
            movement = f"补丁 {patch['delta']} px，横纵残差 {data['residual']} px，相关 {patch['corr']}"
            if region == 'torso':
                shift = residual >= 3 and min(ref['corr'], patch['corr']) >= .83
            else:
                shift = (residual >= 3 and patch['corr'] >= .61 or
                         residual >= 2 and patch['corr'] >= .78 and _norm(patch['delta']) >= 3)
                if 'eye_window' in a and 'eye_window' in b:
                    eye = _diff(a['eye_window']['center'], b['eye_window']['center'])
                    extra = _diff(ref['delta'], eye)
                    data.update(eye_delta=eye, eye_residual=extra)
                    if _norm(_diff(patch['delta'], eye)) <= 1:
                        movement += f"，眼区 {eye} px"
                        if family == 'walk' and abs(extra[1]) >= 2 and abs(eye[1]) >= 2:
                            shift = True
            if shift:
                flag(key+'_shift', label+'位移异常候选', f"原版{label}纹理位移 {ref['delta']} px",
                     movement,
                     "在固定坐标连看前后帧，确认头颈和肩腰的相对运动，保留原版重心起伏。")

        head = pair['face']
        u, v = a['candidate'], b['candidate']
        if head['state'] != 'matched' or not u or not v:
            continue
        delta = _diff(u['eye'], v['eye'])
        if _norm(_diff(head['patch']['delta'], delta)) > 1.6:
            head['detail'] = 'uncertain'
            continue
        head['detail'] = dict(eye_delta=delta, chin_delta=_diff(u['chin'], v['chin']))
        first, second = a['original_candidate'], b['original_candidate']
        if first and second and first == u and second == v:
            continue
        blink = first and second and abs(first['ink_width']-second['ink_width']) >= 2
        changes = []
        if 'span' in u and 'span' in v and 2 <= abs(u['span']-v['span']) <= 4:
            changes.append(f"两处头饰亮区间距 {u['span']}→{v['span']}")
        previous = rows[k-1]['candidate'] if k or loop else None
        rebound = (previous and len(frames) >= 3 and
                   previous['ink_width']-u['ink_width'] >= 2 and v['ink_width'] > u['ink_width'])
        if not blink and (abs(u['ink_width']-v['ink_width']) >= 2 or rebound):
            changes.append(f"眼线暗点宽 {u['ink_width']}→{v['ink_width']}")
        if (abs(u['eye_to_chin']-v['eye_to_chin']) >= 2 or
                abs(u['jaw'][2]-v['jaw'][2]) >= 3 and abs(u['relaxed_width']-v['relaxed_width']) >= 2):
            changes.append(f"亮颌宽 {u['jaw'][2]}→{v['jaw'][2]}，眼到颌底 {u['eye_to_chin']}→{v['eye_to_chin']}")
        if changes and head['original']['corr'] >= .68:
            flag('portrait_detail', '眼线、下颌或头饰变化', '原版头部方向相近，分开核对各部位',
                 '，'.join(changes)+' px（候选）', '辨别眨眼、转头与头发遮挡。亮区变化不能证明整头缩放。')
    return result
