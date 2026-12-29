"""Locate intervals to review from known frame mappings or aligned measurements."""
import argparse
import csv
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path


def protected_pixels(before, after, allowed):
    """Check bit-preserved pixels in equal-coordinate, unencoded integer buffers."""
    import numpy as np
    if (before.shape != after.shape or before.ndim not in (2, 3)
            or before.dtype != after.dtype or before.dtype.kind != 'u'
            or before.dtype.itemsize > 2 or allowed.dtype != np.bool_
            or allowed.shape != before.shape[:2] or allowed.all()):
        raise ValueError('需要同形同位的 8/16 位无符号帧及含保护区的二维布尔许可遮罩')
    delta = np.abs(before.astype(np.int32) - after.astype(np.int32))
    if delta.ndim == 3:
        delta = delta.max(axis=2)
    delta[allowed] = 0
    y, x = np.nonzero(delta)
    return dict(protected=int((~allowed).sum()), changed=int(x.size), peak=int(delta.max()),
                bbox_xyxy=[int(x.min()), int(y.min()), int(x.max()), int(y.max())] if x.size else None)


def first_frame_changes(before, after, target, linked, *, history=None, history_mask=None):
    """Compare fixed-coordinate lossless buffers. Masks must describe the plan, not the diff.

    For an aligned, expected pixel-identical historical region, provide both
    history and history_mask. Other historical attributes need separate measures.
    """
    import numpy as np

    shape = before.shape[:2]
    masks = (target, linked) if history_mask is None else (target, linked, history_mask)
    if any(m.dtype != np.bool_ or m.shape != shape for m in masks):
        raise ValueError("各区须为与画面同尺寸的二维布尔遮罩")
    if np.any(target & linked) or not target.any():
        raise ValueError("目标区不可为空，联动区须与目标区分开")
    if (history is None) != (history_mask is None):
        raise ValueError("历史对照须同时提供可比参照与对应区域")
    if history_mask is not None and not history_mask.any():
        raise ValueError("历史对照没有可比像素")
    allowed = target | linked
    if allowed.all():
        raise ValueError("全图处理应按获准变换和属性复核，不能用全图许可跳过保护检查")

    def measure(source, mask):
        if not mask.any():
            return None
        stats = protected_pixels(source, after, ~mask)
        return dict(pixels=stats.pop("protected"), **stats)

    fixed = measure(before, ~allowed)
    prior = measure(history, history_mask) if history is not None else None
    return dict(strict=fixed, target=measure(before, target), linked=measure(before, linked),
                history=prior, strict_changed=bool(fixed["changed"]),
                history_changed=bool(prior["changed"]) if prior is not None else None,
                note="仅核对同位像素。另查联动是否必要、区内属性及累计变化。")
