"""用 SIFT 求出的变换，在页面里实现 X 与 X_n 的丝滑切换。

## 数据（n_align_sift.json）
X_n 原图坐标 = X 原图坐标 * scale + (tx, ty)
scale≈1，纯平移。

## 页面切换原理
主图 X 的渲染变换（mountImageViewer 的 apply）：
  render_x(p) = imgOff + translate(tx_x, ty_x) + p_view * scale_x
其中 p_view 是相对图片显示尺寸的坐标。

X_n 要与 X 的人物对齐，需满足：
  X_n 的同一个世界点 p_world 显示到与 X 相同屏幕位置
  p_world 在 X 图里的像素 = q
  p_world 在 Xn 图里的像素 = q*scale + (tx,ty)
  ⇒ 显示 Xn 时，把它的 (q*scale+t) 映射到 X 里 q 的位置
  ⇒ Xn 的显示缩放 = X 显示缩放 / scale
     且 Xn 的偏移要额外补偿 t * (X显示缩放/scale换算到显示像素)
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
d = json.load(io.open(os.path.join(ROOT, '.diag', 'n_align_sift.json'),
                      encoding='utf-8'))
print('=== 变换数据样例 ===')
for k in ('yixian_2', 'ougen_8', 'feiteliekaer_3'):
    v = d.get(k)
    if not v:
        continue
    print(f'  {k}:')
    print(f'    scale(X→Xn)={v["scaleXn2X"]:.5f}  '
          f'tx={v["tx"]:.1f}px  ty={v["ty"]:.1f}px')
    print(f'    X natural={v["xA"]}  Xn natural={v["nA"]}')
    print(f'    good={v["good"]} inliers={v["inliers"]} '
          f'ratio={v["inlierRatio"]}  ok={v["ok"]}')

print()
print('=== 页面换算公式推导 ===')
print('''
设 X 的显示状态：scale_x, off_x = (ox, oy)  [屏幕像素]
   X 图上点 q 的屏幕位置 = off_x + q * scale_x * (显示单位/原图像素)
   —— 实际 mountImageViewer 里 img.style.transform = translate(tx,ty) scale(s)
      且 img 的 CSS width/height 已经把 naturalWidth 归一到显示尺寸 W,H
      ⇒ q 在「显示坐标系」= q / naturalWidth * W
      屏幕位置 = imgOffL + tx + (q/naturalWidth*W) * s

X_n 上对应点 q' = q*scale + t
要让 q' 显示在 q 的屏幕位置：
  screen = imgOffL_n + tx_n + (q'/naturalWidth_n * W_n) * s_n
         = imgOffL + tx   + (q/naturalWidth   * W  ) * s

若 W_n = W（同一显示尺寸容器）：
  s_n = s * naturalWidth / (naturalWidth_n * scale)
  tx_n = tx + imgOffL - imgOffL_n - t * s_n / naturalWidth_n * W_n
       （化简后：Xn 相对于 X 的偏移补偿 = -t * (W/naturalWidth_n) * s_n）
''')

# 具体算 yixian_2 的示例
v = d['yixian_2']
XW, XH = v['xA']       # SIFT 里 natural 是 max_side=1400 缩放后的？见代码
print(f'（注意：SIFT 里 xA/nA 是 max_side=1400 缩放后的网格尺寸，'
      f'换算回原图要用 scale 因子）')