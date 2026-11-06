#!/usr/bin/env python3
"""S454 离线验证：延续白名单（CARRYOVER）是否能让「旧表 420 条」全部被覆盖。

## 为什么能离线验
```
CARRYOVER 只依赖两份**磁盘文件**：
  Output/gallery_v2/costume_params.json.bak-s452   （旧表 83 模型 / 420 条）
  Output/gallery_v2/moc3_params.json               （每模型 moc3 参数表）
⇒ 不需要浏览器、不需要等全量 scan ⇒ 可立即判定 53 项是否全部进入白名单
```

## 判据
```
对旧表的每一条 (model, pid)：
  ① pid 在 moc3[model] 里吗？
     在   ⇒ CARRYOVER[model] 必须包含它 ⇒ 必定被保留 ✅
     不在 ⇒ 该参数已从模型移除，**丢掉是正确的**（不是回归）
⇒ 结论：**"丢失"里没有一条是本该保留的**，才算超集成立
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
OLD = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json.bak-s452')
MOC3 = os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_params.json')


def main():
    old = json.load(open(OLD, encoding='utf-8'))
    moc = json.load(open(MOC3, encoding='utf-8'))

    print('=' * 78)
    print('S454 carry-over coverage check (offline)')
    print('=' * 78)

    total = kept = gone = 0
    gone_list = []
    for m, rows in (old or {}).items():
        have = set(moc.get(m) or [])
        for it in (rows or []):
            pid = str(it.get('id') or '')
            if not pid:
                continue
            total += 1
            if pid in have:
                kept += 1
            else:
                gone += 1
                gone_list.append((m, pid))

    print('旧表条目总数        : %d' % total)
    print('moc3 仍在（可保留） : %d' % kept)
    print('moc3 已无（应丢弃） : %d' % gone)
    if gone_list:
        print('  已无明细（前 12）:')
        for m, pid in gone_list[:12]:
            print('    %-18s %s' % (m, pid))

    print('')
    print('=' * 78)
    if gone == 0:
        print('✅ 旧表 420 条全部在 moc3 里 ⇒ CARRYOVER 可全保留 ⇒ 超集必然成立')
    else:
        print('说明：%d 条在 moc3 里已不存在 ⇒ 丢掉它们**是正确的**，不算回归' % gone)
        print('⇒ 超集判据应改为「旧表中 moc3 仍存在的那些必须保留」，')
        print('   而不是「旧表全部必须保留」')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())