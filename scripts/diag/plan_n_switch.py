"""页面「原图/无背景」丝滑切换：用 SIFT 变换参数对 X_n 做 CSS 补偿。

## 数据
`n_align_sift_full.json`：X_n 原图坐标 = X 原图坐标 * scale + (tx, ty)
scale≈1，纯平移。

## 页面实现原理（不改索引结构，最简）
用户点「无背景版」时：
  1. 记录当前 X 的视图状态（scale_x, tx_x, ty_x, 主图自然尺寸）
  2. 换成 X_n 的 src
  3. 按 SIFT 参数算出 X_n 的视图状态，使人物落在**同一屏幕位置**

推导：
  设 X 图上一个点 p，屏幕位置 = off + T_x + p_display * s_x
  其中 p_display = p / naturalW_x * W（W = CSS 显示宽）
  X_n 上对应点 p' = p*scale + t
  要 p' 显示在 p 的屏幕位置：
    off + T_n + p'_display * s_n = off + T_x + p_display * s_x
    p'_display = (p*scale + t)/naturalW_n * W
  若 s_n 取 s_x * naturalW_x/(naturalW_n*scale)，则
    p'_display * s_n = p/naturalW_x*W*s_x + t/naturalW_n*W*s_n
    ⇒ T_n = T_x - t/naturalW_n*W*s_n

  简化（scale≈1 且 naturalW 接近时）：
    s_n ≈ s_x
    T_n ≈ T_x - t * (W/naturalW_n) * s_n
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

# 用 8 对样本算具体数值，验证公式
d = json.load(io.open(os.path.join(ROOT, '.diag', 'n_align_sift.json'),
                      encoding='utf-8'))
print('=== 页面切换参数示例（假设显示宽 W=1044px）===')
W = 1044
for k in ('yixian_2', 'ougen_8', 'feiteliekaer_3', 'adaerbote_2'):
    v = d.get(k)
    if not v:
        continue
    nx, ny = v['nA']     # SIFT 网格里的自然尺寸（max_side=1400）
    # 真实自然尺寸（从 xA 与真实比例推）
    rx, ry = v['xA']
    # 换算：SIFT tx/ty 已在原图坐标系
    tx, ty, sc = v['tx'], v['ty'], v['scaleXn2X']
    # 假设 s_x = 1, T_x = 0，X 显示宽 = W
    # X_n 显示宽也用 W
    # s_n 使人物同尺寸: s_n = sc（因为 SIFT 变换已含 scale）
    # 实际：显示 X_n 时用 img 的 CSS width=W（同样铺满），
    #       需要 transform 补偿 t：Δ = -t / naturalW_n * W * s_n
    dTx = -tx / (v['nA'][0] / 1400 * 1400) * W   # 近似
    print(f'  {k:20s} t=({tx:8.1f},{ty:8.1f})  '
          f'需要补偿 ΔT≈({-tx / max(1,v["nA"][0]) * W:8.1f},'
          f'{-ty / max(1,v["nA"][1]) * W:8.1f}) px（按网格 natural 估）')
print()
print('⚠️ 上面的换算用 SIFT 网格尺寸不精确，页面应该用 img.naturalWidth。')
print('   精确公式：ΔT = -t / naturalW_n * W_display * s_n')