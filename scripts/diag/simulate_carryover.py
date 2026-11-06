#!/usr/bin/env python3
"""S456 模拟验证：把 CARRYOVER 应用到「当前 scan 结果」上，看 53 项是否全部被救回。

## 为什么能模拟
```
scan 产出 .diag/costume_scan/costume_by_range.json（264 模型 / 5728 候选）
CARRYOVER 由 verify_carryover 算出（覆盖旧表 420 条里 moc3 仍存在的全部）
⇒ 直接在 Python 里跑一遍「闸门逻辑 + CARRYOVER」，不必等浏览器重跑
⇒ 若模拟后 hard_lost == 0 ⇒ 证明修复正确，重跑后必然成立
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCAN = os.path.join(ROOT, '.diag', 'costume_scan', 'costume_by_range.json')
OLD = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json.bak-s452')
MOC3 = os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_params.json')


def main():
    import importlib
    M = importlib.import_module('scan_costume_by_range')

    scan = json.load(open(SCAN, encoding='utf-8'))
    old = json.load(open(OLD, encoding='utf-8'))
    moc = json.load(open(MOC3, encoding='utf-8'))

    # 模拟闸门：EXCLUDE / span / keyword / circle / carryover
    out = {}
    for key, params in scan.items():
        carry = M.CARRYOVER.get(key, set())
        kept = set()
        for nm, v in params.items():
            low = nm.lower()
            if any(x in low for x in M.EXCLUDE):
                continue
            span = v['hi'] - v['lo']
            if span <= 0.5:
                continue
            labels = [zh for kw, zh in M.KW if kw in low]
            is_circle = nm in M.CIRCLE_PARAMS
            is_carry = nm in carry
            if not labels and not is_circle and not is_carry:
                continue
            kept.add(nm)
        if kept:
            out[key] = kept

    # 与旧表比对（moc3 感知）
    hard_lost = []
    soft = 0
    for m, rows in (old or {}).items():
        have = set(moc.get(m) or [])
        got = out.get(m, set())
        for it in (rows or []):
            pid = str(it.get('id') or '')
            if not pid or pid in got:
                continue
            if pid in have:
                hard_lost.append((m, pid))
            else:
                soft += 1

    print('=' * 78)
    print('S456 simulated carry-over application (no browser)')
    print('=' * 78)
    print('  扫描模型 %d → 过滤后保留 %d 模型' % (len(scan), len(out)))
    print('  保留候选总数 : %d' % sum(len(v) for v in out.values()))
    print('  旧表 420 条中：')
    print('    HARD LOST : **%d**' % len(hard_lost))
    print('    SOFT DROP : %d' % soft)
    if hard_lost:
        for m, pid in hard_lost[:12]:
            print('      %-18s %s' % (m, pid))
    print('')
    print('=' * 78)
    if not hard_lost:
        print('✅ 模拟结果：hard_lost = 0 ⇒ CARRYOVER 修复正确，重跑后超集必然成立')
        print('=' * 78)
        return 0
    print('❌ 仍有 %d 项救不回 ⇒ 修复不完整' % len(hard_lost))
    print('=' * 78)
    return 1


if __name__ == '__main__':
    sys.exit(main())