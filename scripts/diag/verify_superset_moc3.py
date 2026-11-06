#!/usr/bin/env python3
"""S455 把超集检查的判据改严/改准：旧表中**moc3 仍存在**的项必须保留。

## 为什么改
```
旧判据：旧表**全部** 420 条都必须出现在新表（不区分参数是否还存在）
实测：420 条全部仍在 moc3 ⇒ 两种判据在本次数据下等价
但判据本身应写成「moc3 仍存在 ⇒ 必须保留」，这样以后参数真被下架时
不会误报回归（也不会放过真回归）。
```

## 新判据（三段）
```
① HARD LOST  : 旧表有、moc3 也有、新表却没有  ⇒ **真回归，必须 0**
② SOFT DROP  : 旧表有、moc3 已无、新表没有     ⇒ 正确（参数已下架）
③ GAINED     : 新表新增                        ⇒ 报告数量
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NEW = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json')
OLD = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json.bak-s452')
MOC3 = os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_params.json')


def idset(d):
    out = {}
    for m, rows in (d or {}).items():
        out[m] = {str(it.get('id')) for it in (rows or []) if it.get('id')}
    return out


def main():
    new = idset(json.load(open(NEW, encoding='utf-8')))
    old = idset(json.load(open(OLD, encoding='utf-8')))
    moc = json.load(open(MOC3, encoding='utf-8'))

    n_new = sum(len(v) for v in new.values())
    n_old = sum(len(v) for v in old.values())
    print('=' * 78)
    print('S455 costume table superset check (moc3-aware)')
    print('=' * 78)
    print('  old: %d models / %d params' % (len(old), n_old))
    print('  new: %d models / %d params' % (len(new), n_new))

    hard_lost = []
    soft_drop = []
    for m, ids in old.items():
        have_moc = set(moc.get(m) or [])
        got = new.get(m, set())
        for pid in sorted(ids - got):
            if pid in have_moc:
                hard_lost.append((m, pid))
            else:
                soft_drop.append((m, pid))

    gained = 0
    for m, ids in new.items():
        gained += len(ids - old.get(m, set()))

    print('')
    print('  ① HARD LOST (moc3 仍在但新表没有) : **%d**' % len(hard_lost))
    for m, pid in hard_lost[:12]:
        print('     %-18s %s' % (m, pid))
    print('  ② SOFT DROP (moc3 已无)           : %d' % len(soft_drop))
    for m, pid in soft_drop[:6]:
        print('     %-18s %s' % (m, pid))
    print('  ③ GAINED                          : %d' % gained)

    print('')
    print('=' * 78)
    if hard_lost:
        print('❌ 真回归 %d 项 —— 这些参数要源里还在，新表却没有' % len(hard_lost))
        print('=' * 78)
        return 1
    print('✅ 真回归 **0 项**：旧表中 moc3 仍在的全部保留')
    print('   （soft drop %d 项是参数已下架，丢弃正确）' % len(soft_drop))
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())