"""Measure two background bands on clean frames. Read-only diagnostic, no pass threshold."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def samples(points, side, interval):
    # Image coordinates: x right, y down. Right of a downward path points left.
    delta = np.diff(points, axis=0)
    lengths = np.linalg.norm(delta, axis=1)
    if not len(lengths) or np.any(lengths < 1):
        raise ValueError("Need at least two distinct contour points, >= 1 px apart")
    length = np.r_[0, np.cumsum(lengths)]
    t = np.linspace(0, length[-1], int(np.ceil(length[-1])) + 1)
    xy = np.column_stack([np.interp(t, length, line) for line in points.T])
    tangent = np.gradient(xy, axis=0)
    normal = np.column_stack([-tangent[:, 1], tangent[:, 0]])
    norm = np.linalg.norm(normal, axis=1)
    if norm.min() < .1:
        raise ValueError("Split the contour at sharp turns")
    sign = 1 if side == 'right' else -1
    step = np.arange(interval[0], interval[1]+1)
    loc = xy[:, None, :] + (sign * normal / norm[:, None])[:, None, :] * step[None, :, None]
    return np.unique(np.rint(loc.reshape(-1, 2)).astype(int), axis=0)


def measure(path, groups, scale):
    with Image.open(path) as im:
        if im.mode not in ('RGB', 'L') or 'transparency' in im.info:
            raise ValueError("Use an opaque 8-bit RGB or grayscale frame")
        w, h = im.size
        if any((g < 0).any() or (g >= [w,h]).any() for g in groups):
            raise ValueError("Sample outside image, shorten contour or adjust both bands")
        pts = np.vstack(groups)
        pad = int(np.ceil(scale * 12)) + 2
        x, y = np.maximum(pts.min(axis=0)-pad, 0)
        u, v = np.minimum(pts.max(axis=0)+pad+1, [w,h])
        y8 = np.asarray(im.crop((x,y,u,v)).convert('RGB'),float) @ [.2126,.7152,.0722]
    lo, mid, base = [gaussian_filter(y8,s*scale) for s in (.56,1.25,2.65)]
    detail, grain = lo-mid, mid-base
    gy, gx = np.gradient(grain)
    def stats(pts):
        c, r = (pts-[x,y]).T
        j = (r,c)
        a, b = gx[j], gy[j]
        aa, bb, ab = (float(np.mean(z)) for z in (a*a, b*b, a*b))
        energy = aa + bb
        ang = np.degrees(.5*np.arctan2(2*ab, aa-bb)) + 90
        return dict(n=len(c), luma=float(y8[j].mean()), detail=float(detail[j].std()),
                    grain=float(grain[j].std()), rms=float(y8[j].std()),
                    direction_deg=float(ang % 180) if energy>1e-12 else None,
                    coherence=float(np.hypot(aa-bb,2*ab)/energy) if energy>1e-12 else None)
    near, far = map(stats,groups)
    ratios = {k: near[k]/far[k] if far[k]>1e-6 else None for k in ('detail','grain','rms')}
    return dict(file=str(path), size=[w,h], near=near, far=far, near_over_far=ratios)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('images', nargs='+', type=Path)
    p.add_argument('--edge', required=True, help='Ordered x,y pairs separated by spaces, e.g. "20,50 90,100"')
    p.add_argument('--side', required=True, choices=['left','right'], help='Background side while walking along the edge')
    p.add_argument('--near', type=int, nargs=2, required=True, metavar=('MIN','MAX'))
    p.add_argument('--far', type=int, nargs=2, required=True, metavar=('MIN','MAX'))
    p.add_argument('--scale',type=float,default=1,help='Filter scale in native pixels, 1 for 1080p example')
    opt = p.parse_args()
    try:
        if not (0 < opt.near[0] <= opt.near[1] < opt.far[0] <= opt.far[1] and 0 < opt.scale < 100):
            raise ValueError("Expected ordered, disjoint, positive bands and valid scale")
        pts = np.array([[float(z) for z in xy.split(',')] for xy in opt.edge.split()])
        if pts.ndim!=2 or pts.shape[1]!=2 or not np.isfinite(pts).all():
            raise ValueError("Provide finite x,y pairs")
        with Image.open(opt.images[0]) as im:
            if (pts<0).any() or (pts>=im.size).any() or opt.far[1]>sum(im.size):
                raise ValueError("Check coordinates or distances")
        groups = [samples(pts,opt.side,d) for d in (opt.near,opt.far)]
        if set(map(tuple,groups[0])).intersection(map(tuple,groups[1])):
            raise ValueError("Overlapping samples, split contour or change band limits")
        results = [measure(path,groups,opt.scale) for path in opt.images]
        if any(x['size']!=results[0]['size'] for x in results):
            raise ValueError("Measure different sizes separately at corresponding positions")
        print(json.dumps(dict(edge=pts.tolist(),side=opt.side,near_px=opt.near,far_px=opt.far,
                              scale=opt.scale,images=results),ensure_ascii=False,allow_nan=False,indent=2))
    except (ValueError, OSError) as e:
        p.error(str(e))


if __name__ == '__main__':
    main()
