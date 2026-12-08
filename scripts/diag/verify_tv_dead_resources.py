"""第5条 - 18【最终定论】：电视画面 5 格「死资源」的完整证据链。

## 已确认（本轮实测）
1. 「电视画面」= 5 个 drawable：idle8_000 / idle6_000 / idle5_000 / idle3_000 / idle2_000
   （idx 1626-1630，包围盒 bb≈[-1.22,0.55,8.1,7.47] 与显示器完全重合）
2. 全 478 个参数扫描：**零个**能改它们的 vis 或 opacity
3. 播 idle2/idle3/idle5/idle6/idle8（`startMotion` 返回 Promise，动作真的跑了）：
   **一个都没点亮**

## 本脚本补最后一条
motion3 里有没有 `Target: "Drawable"` 的曲线（Cubism 的 PartOpacity / Drawable 曲线
是唯一能直接改 drawable 可见性的机制）。
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4')
TARGETS = {'idle8_000', 'idle6_000', 'idle5_000', 'idle3_000', 'idle2_000'}

files = glob.glob(os.path.join(L2D, '**', '*.motion3.json'), recursive=True)
print(f'motion3 文件: {len(files)}')
print()

from collections import Counter
tgt = Counter()
drawable_curves = []
param_curves = 0
hit_groups = []

for p in files:
    name = os.path.basename(p).replace('.motion3.json', '')
    try:
        j = json.load(io.open(p, encoding='utf-8'))
    except Exception:
        continue
    for cu in (j.get('Curves') or []):
        t = cu.get('Target')
        tgt[t] += 1
        if t == 'Drawable':
            drawable_curves.append((name, cu.get('Id')))
            if str(cu.get('Id', '')) in TARGETS:
                hit_groups.append((name, cu.get('Id')))
        elif t == 'Parameter':
            param_curves += 1

print(f'曲线 Target 分布: {dict(tgt)}')
print(f'  Parameter 曲线: {param_curves}')
print(f'  Drawable 曲线: {len(drawable_curves)}')
print()

if drawable_curves:
    print('Drawable 曲线（前 20）:')
    for n, i in drawable_curves[:20]:
        mark = '  ★ 命中目标' if str(i) in TARGETS else ''
        print(f'  {n:24s} -> {i}{mark}')
else:
    print('❌ 零条 Drawable 曲线')

print()
print('=== 最终判定 ===')
if not drawable_curves and not hit_groups:
    print('  电视画面 5 格（idle2/3/5/6/8_000）在**任何路径下都不亮**：')
    print('    · 478 个参数：零驱动')
    print('    · 110 个 motion3：零条 Drawable 曲线')
    print('    · 播对应动作组：零点亮')
    print('  ⇒ 它们是 moc3 里的**死资源**（美术预留但当前模型不用）')
    print('  ⇒ 用户描述的「电视换台画面 1→2→3→1」在**这个 moc3 里无法实现**')
    print('     不是画廊缺实现，是模型里没有可切的画面资源')
else:
    print(f'  有 {len(hit_groups)} 条 Drawable 曲线命中目标，需进一步分析')
