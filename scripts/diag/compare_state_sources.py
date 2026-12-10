"""核实 state_params（motion_chain）与 stateParams（l2d_behavior）的关系。

## 背景
```
两个数据源：
  Output/gallery_v2/motion_chain.json    264 模型，键是 state_params（下划线）
  Output/gallery_v2/l2d_behavior/*.json  131 模型，键是 stateParams（驼峰）

页面：
  index.html:4954  stateParams = Set(Object.keys(chainModel.state_params))
                   ↑ chainModel 来自 motion_chain.json
  我的 readZones   __l2Behavior(sk).stateParams
                   ↑ 来自 l2d_behavior/*.json

⇒ 两组不同的数据，可能是不同生成器、不同口径
```

## 本脚本要回答
```
① 两份数据是否一致？
② readZones 应该读哪个？（页面侧已有的 stateParams 更权威，因为它是产品路径）
③ 如果不同，差异多大？
```
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

MC = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json')
BH = os.path.join(ROOT, 'Output', 'gallery_v2', 'l2d_behavior')

print('=== ① 加载两个数据源 ===')
mc = json.load(io.open(MC, encoding='utf-8'))
mcs = mc.get('models') or {}
print('  motion_chain: %d 模型' % len(mcs))

bh = {}
if os.path.isdir(BH):
    for fn in os.listdir(BH):
        if fn.endswith('.json') and fn != '_index.json':
            try:
                bh[fn[:-5]] = json.load(io.open(os.path.join(BH, fn), encoding='utf-8'))
            except Exception:
                pass
print('  l2d_behavior: %d 模型' % len(bh))

print()
print('=== ② 交集模型的字段对比 ===')
common = sorted(set(mcs.keys()) & set(bh.keys()))
print('  交集 %d 个模型' % len(common))

diffs = []
for k in common[:200]:
    sp_a = set((mcs[k].get('state_params') or {}).keys())
    sp_b = set((bh[k].get('stateParams') or {}).keys())
    if sp_a != sp_b:
        diffs.append((k, len(sp_a), len(sp_b), sp_a - sp_b, sp_b - sp_a))

print('  字段集不同的模型: %d / %d' % (len(diffs), len(common[:200])))
for k, na, nb, only_a, only_b in diffs[:6]:
    print('    %-22s motion_chain=%d  l2d_behavior=%d' % (k, na, nb))
    if only_a:
        print('      only in motion_chain: %s' % list(only_a)[:4])
    if only_b:
        print('      only in l2d_behavior: %s' % list(only_b)[:4])

print()
print('=== ③ 关键样本对照 ===')
for k in ['aerbien_3', 'adaerbote_3', 'xiafei_4']:
    a = mcs.get(k, {})
    b = bh.get(k, {})
    print('  %s:' % k)
    print('    motion_chain.state_params : %d' % len(a.get('state_params') or {}))
    print('    l2d_behavior.stateParams  : %d' % len(b.get('stateParams') or {}))
    print('    motion_chain.clip_state_carry: %d' % len(a.get('clip_state_carry') or {}))

print()
print('=== ④ 结论 ===')
print('''  两者是**不同的产物**：
    motion_chain.json  ← build_motion_chain_map.py（动作链/回落）
    l2d_behavior/*.json ← build_l2d_behavior.py（行为规格）
    字段名不同（state_params vs stateParams），很可能是两套口径

  readZones 应该读哪个？
    · 页面侧产品路径用的是 motion_chain 的 state_params（index.html:4954）
    · 我的 readZones 读的是 l2d_behavior 的 stateParams
    ⇒ 若要与产品一致，应改用 __l2ChainModel().state_params
    ⇒ 但 l2d_behavior 的 stateParams 语义更完整（含 writtenBy/endValues/origin）
    ⇒ 需确认哪个是 SIREN 对齐的权威源
''')