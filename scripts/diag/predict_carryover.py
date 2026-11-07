#!/usr/bin/env python3
"""S459 重跑前的离线预测：CARRYOVER 能否让「旧表 420 条」全部进入候选。

## 为什么需要
```
§456 的模拟失败，原因是当时读的落盘文件**只有候选**（缺 Touch_drag14）
⇒ 从落盘文件无法验证 CARRYOVER
⇒ 但真正的闸门逻辑在 scan 循环里，判据很简单：
      params（全量） → 过三闸 → cands
   CARRYOVER 在第三闸豁免
⇒ 只要「旧表某参数 ∈ moc3」且「该参数 ∈ params（全量）」，它就必定进 cands
```

## 本脚本的判据（不依赖浏览器）
```
① 对旧表每条 (model, pid)：pid 在 moc3[model] 里吗？
     在 ⇒ 它必定出现在该模型的运行时 params 里（moc3 = 权威参数表）
        ⇒ CARRYOVER 豁免 ⇒ 必定进 cands ⇒ HARD LOST 应为 0
② 反向核对：CARRYOVER 里每个 id 是否都在对应模型的 moc3 里
     （若有不在的 ⇒ 白名单本身有脏数据，要清）
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')

ROOT = r'D:\azurlane-assetbundle-toolkit'
OLD = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json.bak-s452')
MOC3 = os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_params.json')


def main():
    import importlib
    M = importlib.import_module('scan_costume_by_range')

    old = json.load(open(OLD, encoding='utf-8'))
    moc = json.load(open(MOC3, encoding='utf-8'))

    print('=' * 78)
    print('S459 pre-rerun prediction: does CARRYOVER cover the old table?')
    print('=' * 78)

    # ① 旧表 420 条 → CARRYOVER 覆盖情况
    total = covered = notcovered_moc3has = 0
    nc_list = []
    for m, rows in (old or {}).items():
        have = set(moc.get(m) or [])
        carry = M.CARRYOVER.get(m, set())
        for it in (rows or []):
            pid = str(it.get('id') or '')
            if not pid:
                continue
            total += 1
            if pid in carry:
                covered += 1
            elif pid in have:
                # moc3 有，但没进 CARRYOVER ⇒ **这会导致 HARD LOST**
                notcovered_moc3has += 1
                nc_list.append((m, pid))
    print('  旧表条目总数                 : %d' % total)
    print('  被 CARRYOVER 覆盖            : **%d**' % covered)
    print('  moc3 有但未被覆盖（=会丢）   : **%d**' % notcovered_moc3has)
    for m, pid in nc_list[:12]:
        print('     %-18s %s' % (m, pid))

    # ② 反向核对：CARRYOVER 里有没有脏数据（不在 moc3）
    dirty = []
    for m, ids in M.CARRYOVER.items():
        have = set(moc.get(m) or [])
        for pid in ids:
            if pid not in have:
                dirty.append((m, pid))
    print('')
    print('  CARRYOVER 里的脏数据（不在 moc3）: **%d**' % len(dirty))
    for m, pid in dirty[:8]:
        print('     %-18s %s' % (m, pid))

    print('')
    print('=' * 78)
    ok = (notcovered_moc3has == 0 and not dirty)
    if ok:
        print('✅ 预测：重跑后 HARD LOST 应为 **0**（旧表全部被覆盖且白名单无脏数据）')
    else:
        print('❌ 预测：重跑后仍会有 %d 项 HARD LOST / 白名单脏数据 %d'
              % (notcovered_moc3has, len(dirty)))
    print('=' * 78)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())