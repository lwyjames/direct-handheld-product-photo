"""Measure projected outlines from edge samples, labelled corners or plane.py tracks."""
import argparse
import json
from pathlib import Path

import numpy as np
from plane import quad


def from_edges(edges):
    """Intersect adjacent fitted lines. Use pre-screened straight segments only."""
    if len(edges) != 4:
        raise ValueError("按上右下左提供四条边的有效采样")
    lines, residuals = [], []
    for samples in edges:
        points = np.asarray(samples, dtype=float)
        if (points.ndim != 2 or points.shape[1] != 2 or len(points) < 3
                or not np.isfinite(points).all() or len(np.unique(points, axis=0)) < 3):
            raise ValueError("每边至少需要三个不同的有效点")
        center = points.mean(axis=0)
        _, singular, axes = np.linalg.svd(points - center, full_matrices=False)
        if singular[0] <= singular[1] or singular[0] < 1e-8:
            raise ValueError("边线方向不明确")
        normal = axes[-1]
        lines.append([*normal, -normal @ center])
        residuals.append(float(np.max(np.abs((points - center) @ normal))))
    pts = np.cross(np.roll(lines, 1, axis=0), lines)
    if np.any(np.abs(pts[:, 2]) < 1e-6):
        raise ValueError("相邻边近乎平行，需重新标定")
    return quad(pts[:, :2] / pts[:, 2:]), residuals


def measure_corners(points):
    tl, tr, br, bl = quad(points)
    top, bottom, left, right = tr - tl, br - bl, bl - tl, br - tr
    lengths = np.linalg.norm([top, bottom, left, right], axis=1)
    # Signed inclinations from horizontal in image coordinates (y points down).
    a, b = [np.degrees(np.arctan2(y, x)) for x, y in (top, bottom)]
    return dict(top_px=lengths[0], bottom_px=lengths[1],
                left_px=lengths[2], right_px=lengths[3],
                top_span_px=abs(top[0]), bottom_span_px=abs(bottom[0]),
                bottom_over_top_pct=100 * lengths[1] / lengths[0],
                top_deg=a, bottom_deg=b, gap_deg=abs((b - a + 90) % 180 - 90))


def axial_measurements(points):
    """Measure the transverse chord through the middle of the projected axis."""
    tl, tr, br, bl = quad(points)
    start, end = (tl + tr) / 2, (bl + br) / 2
    d = end - start
    length = np.linalg.norm(d)
    if length < 1e-6:
        raise ValueError("长轴不可辨")
    mid = (start + end) / 2
    crossings = []
    for a, b in ((tl, bl), (tr, br)):
        den = (b - a) @ d
        if abs(den) < 1e-9:
            raise ValueError("中段截线与侧边近乎平行")
        u = ((mid - a) @ d) / den
        if not 0 <= u <= 1:
            raise ValueError("中段截线超出侧边，复核长轴及四角")
        crossings.append(a + u * (b - a))
    width = np.linalg.norm(crossings[1] - crossings[0])
    if width < 1e-6:
        raise ValueError("中段宽度不可辨")
    return dict(axis_px=length, mid_width_px=width, axis_over_width=length / width,
                axis_line=np.array([start, end]).tolist(), width_line=np.array(crossings).tolist())


def section_measurements(frame, length):
    segments = np.asarray(frame['sections'], dtype=float)
    if (segments.ndim != 3 or segments.shape[1:] != (2, 2) or len(segments) < 2
            or not np.isfinite(segments).all() or not frame.get('body_part')):
        raise ValueError("注明人体部位并提供至少两条截线的端点")
    widths = np.linalg.norm(segments[:, 1] - segments[:, 0], axis=1)
    if np.any(widths < 1e-6):
        raise ValueError("人体截线过短")
    median = np.median(widths)
    return dict(body_part=frame['body_part'], sections=segments.tolist(),
                section_px=widths.tolist(), median_px=median, body_over_axis_pct=100 * median / length)


def analyse(data):
    rows = []
    for index, frame in enumerate(data['frames']):
        row = dict(frame=index, t=frame.get('t'), support=frame.get('support'))
        try:
            if frame.get('edges') is not None:
                points, residuals = from_edges(frame['edges'])
                row['max_residuals_px'] = residuals
            else:
                points = quad(frame.get('q'))
            row.update(measure_corners(points))
            row['q'] = points.tolist()
            row.update(axial_measurements(points))
            if 'sections' in frame:
                row.update(section_measurements(frame, row['axis_px']))
        except (TypeError, ValueError, np.linalg.LinAlgError) as exc:
            row['review'] = str(exc)
        rows.append(row)
    if not rows:
        raise ValueError("没有可测帧")
    return dict(layer=data.get('layer', '未标注'), frames=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyse(json.loads(args.source.read_text(encoding='utf-8'))),
                     ensure_ascii=False, allow_nan=False, indent=2))
