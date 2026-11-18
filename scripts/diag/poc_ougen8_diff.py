# -*- coding: utf-8 -*-
"""量化 ougen_8 两组参数的画面变化幅度（纯文字指标，不再看图）。

判据：相邻档位的像素差异占比 + 变化包围盒重心位移。
用于回答「哪一组参数在连续地改变构图」。
"""
import os
import sys

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageChops  # noqa: E402

D = os.path.join(ROOT, ".diag", "cubism_fw", "ougen8")

PAIRS = [
    ("MoveCamera", ["MoveCamera_neg1.png", "MoveCamera_0.png", "MoveCamera_1.png"],
     [-1, 0, 1]),
    ("Param373", ["Param373_0.png", "Param373_10.png", "Param373_20.png"],
     [0, 10, 20]),
]


def load(fn):
    im = Image.open(os.path.join(D, fn)).convert("RGB")
    return im


def diff_metrics(a, b):
    if a.size != b.size:
        b = b.resize(a.size, Image.LANCZOS)
    d = ImageChops.difference(a, b).convert("L")
    px = d.load()
    w, h = d.size
    step = 3
    tot = 0
    chg = 0
    sx = sy = 0
    n = 0
    for y in range(0, h, step):
        for x in range(0, w, step):
            tot += 1
            if px[x, y] > 24:
                chg += 1
                sx += x
                sy += y
                n += 1
    ratio = chg / max(1, tot)
    cx = (sx / n / w) if n else None
    cy = (sy / n / h) if n else None
    return ratio, cx, cy, n


def main():
    for name, files, vals in PAIRS:
        print("\n=== %s ===" % name)
        ims = [load(f) for f in files]
        print("  尺寸:", ims[0].size)
        for i in range(len(ims) - 1):
            r, cx, cy, n = diff_metrics(ims[i], ims[i + 1])
            print("  %s=%s → %s : 差异占比 %5.2f%%  变化重心 (%.2f, %.2f)  变化点 %d"
                  % (name, vals[i], vals[i + 1], r * 100,
                     cx if cx else -1, cy if cy else -1, n))
        # 端到端
        r, cx, cy, n = diff_metrics(ims[0], ims[-1])
        print("  端到端 %s → %s : 差异占比 %5.2f%%  重心 (%.2f, %.2f)"
              % (vals[0], vals[-1], r * 100, cx if cx else -1, cy if cy else -1))


if __name__ == "__main__":
    main()