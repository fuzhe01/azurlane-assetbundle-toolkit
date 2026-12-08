"""纠正符纸行为模型：快点点 7+8 时第三张立即出现，不是 6+7 时第二张。

## 真源三个判定区
- 40314306 TouchDrag6: action=touch_drag6, ignore_action=1, 无 focus/down
- 40314307 TouchDrag7: action=touch_drag7, ignore_action=1, 无 focus/down
- 40314308 TouchDrag8: action=touch_drag8, ignore_action=0, focus=1, down=1

## 真源动作曲线
- touch_drag6: Param163 0→1（第一张）
- touch_drag7: Param162 0→1, Param163 全程=1（第二张含第一张）
- touch_drag8: Param164 0→1, Param162=1, Param163=1, 末帧 Param164=1

## 用户正确行为
- 点6播动作贴第一张（过程态）
- 点7播动作贴第二张（过程态），快点7不该瞬间完成
- 快点7和8 ⇒ 第三张立即出现（这是 focus/down 的作用？）

## 待查
ignore_action / focus / down 在 game 代码里的语义；
以及"快点点两个键"如何触发第三个动作快进。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4', 'motion')

# 详细看 touch_drag6/7/8 的符纸曲线时间分布
for name in ('touch_drag6', 'touch_drag7', 'touch_drag8'):
    p = os.path.join(PV, name + '.motion3.json')
    if not os.path.isfile(p):
        continue
    d = json.load(io.open(p, encoding='utf-8'))
    print(f'\n=== {name} Duration={d["Meta"]["Duration"]} ===')
    for c in d.get('Curves') or []:
        cid = c.get('Id')
        cid = cid.get('string') if isinstance(cid, dict) else cid
        if cid not in ('Param163', 'Param162', 'Param164'):
            continue
        sg = c.get('Segments') or []
        print(f'  {cid}: {len(sg)} 段')
        # 采样每 0.5 秒的值（简化线性）
        pts = []
        for i in range(0, len(sg), 3):
            if i + 1 < len(sg):
                pts.append((round(sg[i], 2), round(sg[i + 1], 2)))
        print(f'    关键点: {pts[:16]}')

# 页面里的 focus/down/ignore_action 处理
print()
print('=== 页面 focus / down / ignore_action 的处理 ===')
src = io.open(os.path.join(ROOT, 'gallery_src', 'index.html'),
              encoding='utf-8').read().split('\n')
for i, ln in enumerate(src, 1):
    if ('ignore_action' in ln or 'rec.focus' in ln or 'rec.down' in ln
            or '.focus' in ln and 'action' in ln):
        print(f'  L{i}: {ln.strip()[:120]}')
