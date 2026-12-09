"""算原图与无背景版的「角色内容 bbox」，用于页面精确对齐。

## 为什么（本轮实测证据）
```
ougen_8:
  贴片位置：原图 ncc=0.9901 / 无背景全图最优 ncc=0.9901，align 换算位置差 -1,+0
  ⇒ **贴片相对无背景版没有偏移，align 数学正确**

  但整个角色不一致：
    内容 bbox 中心：原图 50.00%  vs 无背景 52.94%   Δ=+2.94%
    内容高度：      原图 82.97%  vs 无背景 79.47%   Δ=-4.2%（角色变小）
  ⇒ 用户看到的「头部偏离」是**整体偏移**，不是贴片偏移
  ⇒ 页面只做 SIFT 平移，没做内容 bbox 归一化
```

## 输出
`Output/gallery_v2/bgv_content_bbox.json`
```
{ "<base key>": {
    "a":  [w,h, x0,y0,x1,y1],   # 原图：尺寸 + alpha bbox（源图像素）
    "n":  [w,h, x0,y0,x1,y1]    # 无背景版
} }
```
页面用这两组数据把无背景版的内容精确对齐到原图内容。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'bgv_content_bbox.json')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))


def content_bbox(path, alpha_thr=8, sample=4):
    """返回 [W,H,x0,y0,x1,y1]；x1/y1 是**排他**边界。采样加速。"""
    try:
        im = Image.open(path).convert('RGBA')
    except Exception:
        return None
    W, H = im.size
    if sample > 1:
        im = im.resize((max(4, W // sample), max(4, H // sample)), Image.BILINEAR)
    a = np.asarray(im).astype(np.int16)[:, :, 3]
    mask = a > alpha_thr
    if not mask.any():
        return None
    ys, xs = np.where(mask)
    sw, sh = im.size
    # 还原到源图像素
    fx = W / float(sw)
    fy = H / float(sh)
    x0 = int(round(xs.min() * fx))
    y0 = int(round(ys.min() * fy))
    x1 = int(round((xs.max() + 1) * fx))
    y1 = int(round((ys.max() + 1) * fy))
    return [W, H, min(x0, W), min(y0, H), min(x1, W), min(y1, H)]


def main():
    args = sys.argv[1:]
    keys = [a for a in args if not a.startswith('--')]
    apply = '--apply' in args
    if not keys:
        keys = [k for k in slots if os.path.isfile(os.path.join(PV, k + '_n.png'))]
    print(f'待算: {len(keys)} 个')
    out = {}
    if os.path.isfile(OUT):
        try:
            out = json.load(io.open(OUT, encoding='utf-8'))
        except Exception:
            out = {}
    n_ok = n_skip = 0
    for i, k in enumerate(keys):
        a_p = os.path.join(PV, k + '.png')
        n_p = os.path.join(PV, k + '_n.png')
        if not (os.path.isfile(a_p) and os.path.isfile(n_p)):
            n_skip += 1
            continue
        ba = content_bbox(a_p)
        bn = content_bbox(n_p)
        if not ba or not bn:
            n_skip += 1
            continue
        out[k] = {'a': ba, 'n': bn}
        n_ok += 1
        if n_ok <= 6:
            # 顺便报出关键比值
            aw, ah = ba[0], ba[1]
            ach = ba[5] - ba[3]
            nch = bn[5] - bn[3]
            print(f'  {k:22s} 原图内容高 {ach:5d}/{ah}  无背景 {nch:5d}/{bn[1]}  '
                  f'缩放比 {ach/max(1,nch):.4f}')
        if (i + 1) % 100 == 0:
            print(f'  ... {i+1}/{len(keys)}', flush=True)
    print(f'\n成功 {n_ok} / 跳过 {n_skip}')
    if apply:
        io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(out, ensure_ascii=False, separators=(',', ':')))
        print(f'[APPLY] {OUT}  ({os.path.getsize(OUT)//1024} KB)')
    else:
        print('（预览，加 --apply 写盘）')


if __name__ == '__main__':
    main()
