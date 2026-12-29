"""Read-only, independently measured still QA. Python 3, Pillow, NumPy, SciPy."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

from compare_steps import first_frame_changes
from plane import quad


def ensure(cond, msg):
    if not cond:
        raise ValueError(msg)


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pixels(p, size, gray=False):
    with Image.open(p) as im:
        ensure(im.size == tuple(size) and im.format == "PNG" and im.n_frames == 1,
               f"尺寸或文件格式错误 {p.name}")
        ensure(im.mode in (("L",) if gray else ("RGB", "RGBA")), f"通道错误 {p.name}")
        if im.mode == "RGBA":
            ensure(im.getchannel("A").getextrema()[0] == 255, "透明区域需单独处理")
        return np.array(im if gray else im.convert("RGB"))


def project(M, pts):
    X = np.column_stack([pts, np.ones(len(pts))]) @ M.T
    ensure(np.all(np.abs(X[:, 2]) > 1e-8), "投影奇点")
    return X[:, :2] / X[:, 2:], np.abs(X[:, 2]) ** -3


def sample(I, pts):
    return map_coordinates(I, [pts[..., 1] - .5, pts[..., 0] - .5],
                           order=1, mode="constant", cval=np.nan)


def edges(q, base, result, fg, threshold):
    # Probe observed light-on-dark boundaries. Skip ambiguous spans, report coverage.
    z = np.linspace(-3, 3, 121)
    out = []
    for a, b in zip(q, np.roll(q, -1, axis=0)):
        n = (b-a)[::-1] * [-1., 1.]
        n /= np.linalg.norm(n)
        p = a + (b-a) * np.linspace(.14, .86, 71)[:, None]
        xy = p[:, None, :] + z[None, :, None] * n
        valid = (sample(fg.astype(float), xy) == 0).all(axis=1)
        vals = []
        for image in (base, result):
            L = sample(image[:, :, 1].astype(float), xy)
            valid &= (L[:, 0] < threshold) & (L[:, -1] > threshold)
            vals.append(z[(L > threshold).argmax(axis=1)])
        u, v = [x[valid] for x in vals]
        out.append(dict(n=len(v), total=71, step=.05,
                        abs_p95=round(float(np.percentile(abs(v), 95)), 3) if len(v) else None,
                        shift_max=round(float(np.max(abs(u-v))), 3) if len(v) else None))
    return out


def grid(box, size):
    x, y, r, b = box
    ensure(0 <= x < r <= size[0] and 0 <= y < b <= size[1], "锚点越界")
    v, u = np.mgrid[y:b, x:r]
    return np.column_stack([u.ravel(), v.ravel()]) + .5


def anchor(spec, ux, result, H, inv, F, A):
    def weight(data, observed=False):
        r, g, b = data.astype(float).T
        level = spec.get("observed", spec["level"]) if observed else spec["level"]
        values = {"red": r - np.maximum(g, b) - level, "blue": b-r-level,
                  "dark": level-g, "light": g-level}[spec["kind"]]
        w = np.maximum(0., values)
        ensure(np.count_nonzero(w) >= 3, "锚点不可辨 " + spec["name"])
        return w
    box = spec["box"]
    p = grid(box, ux.shape[1::-1])
    xy, scale = project(H, p)
    ideal = np.average(xy, axis=0, weights=scale*weight(ux[tuple(p.astype(int).T[::-1])]))
    x, y = np.maximum(0, np.floor(xy.min(axis=0)).astype(int)-2)
    r, b = np.minimum(result.shape[1::-1], np.ceil(xy.max(axis=0)).astype(int)+2)
    obs = grid([x, y, r, b], result.shape[1::-1])
    src, _ = project(inv, obs)
    obs = obs[((src >= box[:2]) & (src < box[2:])).all(axis=1)]
    idx = tuple(obs.astype(int).T[::-1])
    ensure((F[idx] == 0).all() and (A[idx] > 240).all(), "请换无遮挡的实测锚点 "+spec["name"])
    actual = np.average(obs, axis=0, weights=weight(result[idx], True))
    return dict(name=spec["name"], expected=ideal.round(3).tolist(), observed=actual.round(3).tolist(),
                error_px=round(float(np.linalg.norm(ideal-actual)), 4))


def compare_text(box, ux, result, H, F, A):
    p = grid(box, ux.shape[1::-1])[::3]
    xy, _ = project(H, p)
    valid = (sample(F.astype(float), xy) == 0) & (sample(A.astype(float), xy) >= 250)
    ensure(valid.mean() > .75, "文字区遮挡过多，另选可观测区域")
    x, y, r, b = box
    region = gaussian_filter(ux[y:b, x:r, 1].astype(float), .95)
    a = region[tuple((p[valid]-[x, y]).astype(int).T[::-1])]
    b = sample(result[:, :, 1].astype(float), xy[valid])
    ensure(min(a.std(), b.std()) > 1, "文字区缺乏可辨信号")
    return round(float(np.corrcoef(a, b)[0, 1]), 4)


def inspect(d, test=None, reference=None):
    manifest = load(d/"manifest.json")
    files = manifest["files"]
    required = {"M1/base.png", "M2/screen.png", "M2/projection.json", "M3/alpha.png",
                "M3/camera.png", "M4/foreground.png", "M5/optics.json", "M6/record.json",
                "still.png", "replay.json", "M6/复用说明.md"}
    ensure(manifest["contract"] == "H1" and required == set(files), "核对 H1 项目及依赖")
    for name in required:
        ensure(digest(d/name) == files[name], "文件完整性不符 "+name)
    c = load(d/"replay.json")
    g = load(d/"M2/projection.json")
    for key in ("canvas", "native", "imageCorners"):
        ensure(c[key] == g[key], "复算参数冲突")
    ensure(c["id"] == manifest["id"] and c["optics"] == load(d/"M5/optics.json"),
           "版本或光学参数冲突")
    w, h = size = c["canvas"]
    W, H = c["native"]
    q = quad(g["imageCorners"])
    M, inv = np.array(g["screenToImage"]), np.array(g["imageToScreen"])
    b = np.array([[0, 0], [W, 0], [W, H], [0, H]])
    ensure(np.max(abs(project(M, b)[0]-q)) < 1e-4 and
           np.max(abs(project(inv, q)[0]-b)) < 1e-4, "正反映射与角点不符")
    ux = pixels(d/"M2/screen.png", (W, H))
    A, C, F = (pixels(d/k, size, True) for k in ("M3/alpha.png", "M3/camera.png", "M4/foreground.png"))
    ensure(not np.any((A > 0) & (C > 0)), "开口侵入硬件")
    ensure(bool(C.any()) == (c["hardware"] == "present") and
           bool(F.any()) == (c["occlusion"] == "present"), "保护层与声明冲突")
    base, final = pixels(d/"M1/base.png", size), pixels(test or d/"still.png", size)
    diff = np.any(base != final, axis=2)
    active = (A > 0) & (F < 255)
    full = (A == 255) & (F == 0)
    checks = first_frame_changes(base, final, full, active & ~full)
    counts = {}
    for name, mask in (("outside", A == 0), ("camera", C > 0), ("opaque", (F == 255) & (A > 0)),
                       ("mixed", (F > 0) & (F < 255) & (A > 0))):
        counts[name] = dict(n=int(mask.sum()), changed=int(diff[mask].sum()))
    checks["zones"] = counts
    errors, pending = [], []
    if checks["strict_changed"]:
        errors.append("保护区发生变化")
    if not diff.any():
        errors.append("未检测到贴屏变化")
    if reference:
        checks["golden_diff"] = int(np.any(pixels(reference, size) != final, axis=2).sum())
        if checks["golden_diff"]:
            errors.append("与指定同位基准不一致")
    qa = c.get("qa", {})
    if "threshold" in qa:
        checks["edges"] = edges(q, base, final, F, qa["threshold"])
        for row in checks["edges"]:
            if row["n"] < qa.get("minEdgeSamples", 35):
                pending.append("边界有效样本不足")
            if row["n"] and max(row["abs_p95"], row["shift_max"]) > qa.get("edgeLimit", 1.):
                errors.append("实测边缘超限")
    else:
        pending.append("需按实际光色另测边缘")
    features = qa.get("anchors", [])
    checks["anchors"] = []
    for i in features:
        try:
            checks["anchors"].append(anchor(i, ux, final, M, inv, F, A))
        except ValueError as exc:
            errors.append(str(exc))
    if len({tuple(i['box']) for i in features}) < 3 or len(checks["anchors"]) < 3:
        pending.append("可辨锚点不足三个")
    if any(a["error_px"] > qa.get("limit", 1.) for a in checks["anchors"]):
        errors.append("锚点偏差超限")
    checks["text"] = {}
    for k, v in qa.get("text", {}).items():
        try:
            checks["text"][k] = compare_text(v, ux, final, M, F, A)
        except ValueError as exc:
            errors.append(k+" "+str(exc))
    if not checks["text"]:
        pending.append("需独立核对页面内容或登记不适用")
    if any(v < qa.get("minCorrelation", .88) for v in checks["text"].values()):
        errors.append("内容局部相关下降")
    return dict(id=c["id"], manifest_sha256=digest(d/"manifest.json"), output_sha256=digest(test or d/"still.png"), errors=sorted(set(errors)), pending=sorted(set(pending)), metrics=checks,
                assessment="仅检验技术项目。实物、握姿、光色、可读性、隐私与发布权限另验。")


def patch(d, original, test):
    rec = load(d/"patch.json")
    ensure(original and digest(original) == rec["original"], "局修直接输入不符")
    ensure(digest(d/"region.png") == rec["maskHash"] and
           digest(d/"corrected.png") == rec["outputHash"], "局修文件不符")
    size = rec["canvas"]
    a = pixels(d/"region.png", size, True)
    z = first_frame_changes(pixels(original, size), pixels(test or d/"corrected.png", size),
                            a == 255, (a > 0) & (a < 255))
    return dict(id=rec["id"], metrics=z, pending=[],
                errors=["局修越界或目标未变化"] if z["strict_changed"] or not z["target"]["changed"] else [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--original", type=Path, help="局修前原件")
    parser.add_argument("--test", type=Path, help="按冻结的授权与基准核对另一个导出图")
    parser.add_argument("--reference", type=Path, help="应当同位逐像素一致的成图")
    args = parser.parse_args()
    if (args.package/"patch.json").is_file():
        result = patch(args.package, args.original, args.test)
    else:
        result = inspect(args.package, args.test, args.reference)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    raise SystemExit(1 if result["errors"] else 2 if result["pending"] else 0)
