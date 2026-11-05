#!/usr/bin/env python3
"""审查「真源名 → 本页实现」映射：剔除**把无关函数当等价**的条目。

## 为什么必须审（本轮自我纠正）
我手写的 43 条映射里，有一部分是「本页没有这个功能 ⇒ 随便映射到一个相邻函数」，
那不是等价实现，是**掩盖缺口**。实测可疑项：
```
真源函数              我填的映射   问题
inShopPreView         apply       本页根本没有「商店预览模式」
setPurchaseOffset     apply       本页没有商店的购买偏移
resetPosition         apply       相机复位是对的（这条合理）
updateShip            sk          本页无换船概念（合理，但应标 skip 而非 port）
l2dCharEnable         enabled     本页 model 没有 enabled 开关（可疑）
SetVisible            visible     本页有 visible 切换（合理）
UpdateAtomSource      __l2SetOpt  本页无 Atom 音源（应标 skip）
UpdateL2dBgmVolume    OPT         本页无 BGM（应标 skip）
```
## 判据
```
port  = 该机制在本页**真的存在且行为对应**
skip  = 与画廊无关（无商店/无 BGM/无换船/无 Atom 音源）—— 登记原因，不算缺口
todo  = 本页确实没有，且属于应实现范围
```
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

# 这些真源函数对应的**功能在画廊里不存在**（不是缺口，是场景差异）
# ⇒ 应归 skip，映射表里删掉；`build_port_manifest.py` 的 SKIP 判定会兜住它们。
DROP_AS_SKIP = {
    'inShopPreView':        '画廊没有「商店预览模式」（真源仅在商店里改 shop_hx）',
    'setPurchaseOffset':    '画廊没有商店购买偏移',
    'updateShip':           '画廊一次只加载一个模型，无换船概念',
    'UpdateAtomSource':     '画廊不使用 Atom 音源（Cri 中间件专属）',
    'UpdateL2dBgmVolume':   '画廊不播 BGM（真源立绘页专属）',
    'l2dCharEnable':        '画廊不动态启用/禁用 Live2dChar（模型整体挂载/卸载）',
    'SetLive2dPlayingCallback': '真源是「注册回调」，画廊用同步查询 IsPlaying 替代 —— 语义等价但实现形态不同，保留 port',
}

raw = io.open(NM, encoding='utf-8', newline='').read()
data = json.loads(raw)

dropped = []
for k, why in DROP_AS_SKIP.items():
    if k in data:
        # 标记为 skip 而非删除（保留证据，避免下次会话重填）
        data[k] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
        dropped.append(k)

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)

print('=' * 88)
print('映射审查结果')
print('=' * 88)
print(f'  重新归类为 skip: {len(dropped)} 条')
for k in dropped:
    print(f'    · {k}: {DROP_AS_SKIP[k]}')
print()
print(f'  剩余映射（按 port 计）: '
      f'{sum(1 for v in data.values() if v.get("verified") and v.get("kind") != "skip")} 条')
