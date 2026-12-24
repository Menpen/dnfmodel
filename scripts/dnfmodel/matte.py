"""Non-destructive matte inspection on native RGBA, including opaque key spill in hair gaps."""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def placements(root, design):
    """Bind coordinates to an actual imported file. A repaired frame cannot inherit old source coordinates."""
    records = {}
    root = Path(root).resolve()
    for path in sorted((root / 'design' / design / 'sheets').glob('*/placement.json')):
        try:
            for item in json.loads(path.read_text('utf-8-sig'))['imports']:
                if item.get('dry_run') or not item.get('source_copy'):
                    continue
                src = (root / item['source_copy']).resolve()
                if not src.is_relative_to(root) or not src.is_file():
                    continue
                for f in item['frames']:
                    if f.get('sha') and f.get('sheet_box') and f.get('offset') and float(f.get('scale', 0)) > 0:
                        records[(int(f['slot']), f['sha'])] = (src, item.get('source_sha256'), f)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return records


@lru_cache(maxsize=4)
def _source(path, digest, mtime):
    if not digest or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        return None
    with Image.open(path) as im:
        if im.width * im.height > 32_000_000:
            return None
        rgba = np.asarray(im.convert('RGBA'))
    # Measure the most common backdrop, not a key parameter recorded after colour correction.
    grid = rgba[::7, ::7]
    pixels = grid[grid[..., 3] > 240, :3]
    if len(pixels) < grid.shape[0]*grid.shape[1]*.4:
        return None
    bg = np.median(pixels, axis=0)
    if np.ptp(bg) > 20 or np.mean(np.max(abs(pixels-bg), axis=1) <= 12) < .35:
        return None
    return rgba, bg


def strong(points):
    return sum(p.get('background_hits',0) >= 8 for p in points) >= 3 or any(
        p.get('strip') and p.get('background_hits',0)>=3 for p in points)


def inspect(image, placement=None):
    """Report leads. Never erode the artwork or silently discard highlights."""
    a = np.asarray(image)
    mask = a[..., 3] > 230
    box = ndi.find_objects(mask.astype(np.uint8), max_label=1)[0]
    result = dict(source='native', points=[], count=0)
    if box is None:
        return result
    y0, x0 = [s.start for s in box]
    mask = mask[box]
    rgb = a[box][:, :, :3].astype(np.int16)
    light = rgb.mean(2)
    # Check a one-pixel line between darker opaque neighbours even if the matte filled the entire hole.
    v, h = (np.array([[1], [0], [1]]), np.array([[1, 0, 1]]))
    neighbour = np.where(mask, light, 999.)
    gap = np.minimum(*(ndi.maximum_filter(neighbour, footprint=f, mode='constant', cval=999.) for f in (v, h))) + 43 < light
    rim = ~ndi.binary_erosion(mask, np.ones((3, 3), bool))
    dark = ndi.minimum_filter(neighbour, 3) + 45 < light
    candidates = mask & ((rim & dark) | gap) & (np.ptp(rgb, 2) <= 42) & (light > 88) & (light < 179)
    source = None
    if placement:
        path, digest, row = placement
        try:
            source = _source(path, digest, path.stat().st_mtime_ns)
        except (OSError, ValueError):
            pass
        if source is not None:
            sheet, bg = source
            result.update(source='sheet', background=bg.tolist())
    pts = []
    for yy, xx in zip(*np.nonzero(candidates)):
        x, y = int(xx)+x0, int(yy)+y0
        evidence = dict(x=x, y=y, rgb=rgb[yy, xx].tolist(), kind='gap' if gap[yy, xx] else 'rim')
        if source is not None:
            sx, sy = [int(np.floor(row['sheet_box'][i]+(c-row['offset'][i]+.5)/row['scale'])) for i,c in enumerate((x, y))]
            pix = sheet[max(0,sy-1):sy+2, max(0,sx-1):sx+2]
            match = int(((np.max(abs(pix[:,:,:3]-bg), axis=2) <= 10) & (pix[:,:,3] > 240)).sum())
            if match < 3:
                continue
            evidence.update(sheet_xy=[sx,sy], background_hits=match)
        elif not gap[yy, xx] and (np.ptp(rgb[yy,xx])>35 or abs(light[yy,xx]-128)>19):
            continue
        pts.append(evidence)
    # Retain coordinates for the reviewer. A lone uncorroborated light pixel is only a weak lead.
    # A uniform strip of grey surrounded by dark pixels has more weight than isolated costume trim.
    gaps = {(p['x'],p['y']) for p in pts if p['kind']=='gap'}
    for pt in pts:
        x,y = pt['x'],pt['y']
        pt['strip'] = any(all((x+i*dx,y+i*dy) in gaps for i in range(j,j+3))
                          for dx,dy in ((0,1),(1,0)) for j in (-2,-1,0))
    if source is None:
        pts = [p for p in pts if p['strip'] and max(p['rgb'])-min(p['rgb']) <= 24]
    else:
        pts = [p for p in pts if p['strip'] or p['background_hits']>=6]
    result.update(points=pts, count=len(pts), strong=strong(pts))
    return result


def series(images, records=None, hashes=None):
    """images and hashes use zero-based slots. A disappearing pixel is stronger evidence than colour alone."""
    records, hashes = records or {}, hashes or {}
    out = {}
    for slot, image in images.items():
        r = inspect(image, records.get((slot,hashes.get(slot))))
        near = [np.asarray(images[s]) for s in range(slot-3,slot+4) if s != slot and s in images]
        for p in r['points']:
            p['opens'] = any(im[p['y'],p['x'],3] < 20 for im in near if im.shape == np.asarray(image).shape)
        r['points'].sort(key=lambda p:(not p['strip'], -p.get('background_hits',0),not p['opens']))
        r['review'] = bool(r.get('strong')) or (r['source']=='native' and sum(
            p['opens'] and p['strip'] and max(p['rgb'])-min(p['rgb'])<=12 for p in r['points']) >= 3)
        out[slot] = r
    return out
