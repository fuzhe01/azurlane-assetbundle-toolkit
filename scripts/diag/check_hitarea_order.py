#!/usr/bin/env python3
"""S690 审核 P0-①：16 个缺 hitarea_order 的模型单列，不参与覆盖率分母。

## 审核的决定性发现（我归因错了一半）
```
264 个模型里 hitarea_order.json 覆盖 **248/264**，**16 个缺失（6.1%）**：
  antu_2 / baifeng_3 / benningdun_2 / bunao_3 / chaijun_6 / feiteliedadi_3 /
  feiteliedadi_4 / feiteliekaer_4 / gangyishawa_3 / guanghui_9 / jinluhao_3 /
  pulimaosi_3 / sailimiye_2 / shi_3 / shuixinghao_2 / wuzang_4

我测的 6 个模型里 **feiteliedadi_4 缺失（0 keys）**
⇒ 它的"推进 12 组 → 0 能进"**主因是 hitarea_order 缺失**，不是几何不可达
⇒ `costumeHitV` 裁决退回 `_i`（数组下标），`hitAt` 的 `c.idx` 也失去真源顺序
⇒ **命中集合本身不可信**
```

## 本脚本
```
① 独立核实 16 个缺失模型（不能只信审核的口述，必须自己验）
② 对每个模型报 hitarea_order 的 key 数
③ 给出"覆盖率统计应分两栏"的名单
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
CAND = [
    os.path.join(ROOT, 'Output', 'gallery_v2', 'hitarea_order.json'),
    os.path.join(ROOT, 'Output', 'gallery_v2', 'data', 'hitarea_order.json'),
    os.path.join(ROOT, 'gallery_src', 'hitarea_order.json'),
]

SAID_MISSING = ['antu_2', 'baifeng_3', 'benningdun_2', 'bunao_3', 'chaijun_6',
                'feiteliedadi_3', 'feiteliedadi_4', 'feiteliekaer_4',
                'gangyishawa_3', 'guanghui_9', 'jinluhao_3', 'pulimaosi_3',
                'sailimiye_2', 'shi_3', 'shuixinghao_2', 'wuzang_4']
TESTED = ['ougen_8', 'baifeng_2', 'aersasi_3', 'zhangwu_2',
          'gaoxiong_7', 'feiteliedadi_4']


def main():
    path = None
    for p in CAND:
        if os.path.isfile(p):
            path = p
            break
    print('=' * 92)
    print('S690 核实 hitarea_order 覆盖率（独立验证审核的发现）')
    print('=' * 92)
    if not path:
        print('  ⚠️ hitarea_order.json 未在候选路径找到：')
        for p in CAND:
            print('     %s  %s' % ('存在' if os.path.isfile(p) else '缺失',
                                   p.replace(ROOT + os.sep, '')))
        return 1
    print('  文件: %s' % path.replace(ROOT + os.sep, ''))
    d = json.load(open(path, encoding='utf-8'))
    keys = sorted(d.keys()) if isinstance(d, dict) else []
    print('  总 key 数: %d' % len(keys))

    # 找出 index 里的全部模型
    idx_path = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
    models = []
    if os.path.isfile(idx_path):
        idx = json.load(open(idx_path, encoding='utf-8'))
        ships = idx.get('ships') if isinstance(idx, dict) else idx
        for s in (ships or []):
            for k in (s.get('live2dSkins') or []):
                models.append(str(k))
    models = sorted(set(models))
    print('  index 里 live2d 模型数: %d' % len(models))

    have = [m for m in models if m in d]
    miss = [m for m in models if m not in d]
    print('  ✅ 有 order: %d' % len(have))
    print('  ❌ 缺 order: %d（%.1f%%）' % (len(miss), 100.0 * len(miss) / max(1, len(models))))
    print('')
    print('  缺失名单（%d 个）:' % len(miss))
    for i in range(0, len(miss), 4):
        print('    ' + '  '.join('%-22s' % m for m in miss[i:i + 4]))

    # 独立核实审核给的 16 个名单
    print('')
    print('  独立核实审核给的 16 个名单:')
    agree = []
    disagree = []
    for m in SAID_MISSING:
        actually_missing = (m in models and m not in d) or (m not in models)
        if actually_missing and m in miss:
            agree.append(m)
        else:
            disagree.append((m, 'in_models=%s in_order=%s' % (m in models, m in d)))
    print('    ✅ 一致（确实缺）: %d 个' % len(agree))
    print('    ⚠️ 不一致: %d 个' % len(disagree))
    for m, why in disagree:
        print('       %-22s %s' % (m, why))

    # 我测的 6 个模型
    print('')
    print('  我测的 6 个模型的 order 状态:')
    for m in TESTED:
        st = '✅ 有 %d keys' % len(d[m]) if m in d and isinstance(d[m], (list, dict)) \
            else ('✅ 有' if m in d else '❌ **缺**')
        flag = '  ← 覆盖率数字不可信，须单列' if m not in d else ''
        print('    %-22s %s%s' % (m, st, flag))

    print('')
    print('=' * 92)
    print('⇒ 覆盖率统计必须分两栏：')
    print('   「有 order」的模型：%d 个 ⇒ 参与覆盖率分母' % len(have))
    print('   「缺 order」的模型：%d 个 ⇒ **不参与分母**（裁决依据本身不可信）' % len(miss))
    print('=' * 92)
    return 0


if __name__ == '__main__':
    sys.exit(main())