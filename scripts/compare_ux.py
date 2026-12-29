"""Read-only matched-edge comparison of a registered same-page H1 result and its base."""
import argparse
import json
from pathlib import Path

import numpy as np
from audit_still import digest, ensure, load, pixels, project, sample


def luma(im):
    return im @ np.array([.2126, .7152, .0722], dtype=np.float32)


def measure(box, H, inv, source, mask, before, after, threshold):
    left, top, right, bottom = box
    ensure(0 <= left < right <= source.shape[1] and 0 <= top < bottom <= source.shape[0], "原稿测区越界")
    quad = [[left, top], [right, top], [right, bottom], [left, bottom]]
    q = project(H, quad)[0]
    x, y = np.floor(q.min(axis=0)).astype(int)
    r, b = np.ceil(q.max(axis=0)).astype(int)
    ensure(x >= 0 and y >= 0 and r <= mask.shape[1] and b <= mask.shape[0], "成图测区越界")
    grid = np.mgrid[y:b, x:r][::-1].reshape(2, -1).T + .5
    coords = project(inv, grid)[0].reshape(b-y, r-x, 2)
    u, v = coords.transpose(2, 0, 1)
    ref = sample(source, coords)
    valid = (u >= left+.5) & (u <= right-.5) & (v >= top+.5) & (v <= bottom-.5)
    valid &= (mask[y:b, x:r] == 255) & np.isfinite(ref)
    ensure(valid.sum() >= 32, "无足够可见样本")
    # Select only by unmodified source and geometry. Never select on either delivered image.
    pairs = []
    for axis in (0, 1):
        eligible = np.diff(valid.astype(int), axis=axis) == 0
        eligible &= np.take(valid, range(valid.shape[axis]-1), axis=axis)
        pairs.append(eligible & (np.abs(np.diff(ref, axis=axis)) >= threshold))
    n = sum(int(p.sum()) for p in pairs)
    ensure(n >= 20, "原稿边缘样本不足")
    result = dict(pairs=n)
    for label, frame in [('before', before), ('after', after)]:
        Y = luma(frame[y:b, x:r])
        ensure(Y[valid].std() > 1, "成图测区缺少信号")
        contrast = sum(np.abs(np.diff(Y, axis=i))[p].sum(dtype=float) for i, p in enumerate(pairs)) / n
        result[label] = dict(edge=round(contrast, 4),
                             correlation=round(float(np.corrcoef(ref[valid], Y[valid])[0, 1]), 5))
    a, b = result['before']['edge'], result['after']['edge']
    result['edge_change_pct'] = round(100*(b/a-1), 2) if a else None
    return result


def compare(d, threshold):
    run = load(d/'replay.json')
    m = load(d/'manifest.json')
    ensure(0 < threshold < 255 and run.get('layerSource'), "需同页同位派生记录与有效阈值")
    for f in ('M1/base.png', 'M2/screen.png', 'M2/projection.json', 'M3/alpha.png', 'still.png', 'replay.json'):
        ensure(digest(d/f) == m['files'][f], "版本不符 "+f)
    for key, name in [('baseSHA256', 'M1/base.png'), ('uxSHA256', 'M2/screen.png')]:
        ensure(run['layerSource'][key] == m['files'][name], "源版本不符 "+name)
    g = load(d/'M2/projection.json')
    H, inv = (np.asarray(g[k]) for k in ['screenToImage', 'imageToScreen'])
    source = luma(pixels(d/'M2/screen.png', g['native']))
    mask = pixels(d/'M3/alpha.png', g['canvas'], gray=True)
    before, after = (pixels(d/f, g['canvas']) for f in ['M1/base.png', 'still.png'])
    boxes = run['qa']['text']
    results = {name: measure(box, H, inv, source, mask, before, after, threshold) for name, box in boxes.items()}
    return dict(id=m['id'], threshold=threshold, boxes=boxes, results=results,
                note="同位置笔画亮度差和原稿相关系数，不能换算成人眼可读性。")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('result', type=Path)
    parser.add_argument('--threshold', type=float, default=25)
    args = parser.parse_args()
    print(json.dumps(compare(args.result, args.threshold), indent=2, ensure_ascii=False))
