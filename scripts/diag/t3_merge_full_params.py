#!/usr/bin/env python3
"""任务3 落地：把全参数探针 + 装扮产物**合并**写入 `param_drawables.json`。

## 背景（§247 我造成的回退）
`build_param_drawables.py --probe` 只测装扮参数（`costume_params_of`），
⇒ 产物从 5.2MB / 每模型 350 键 缩到 96KB / 13 键，**350 个通用键丢失**。

## 恢复方案（本轮）
`scripts/diag/run_param_probe2.py` 能测**全部参数**（`getParameterCount()` 遍历），
但原版只比「首顶点」，漏掉「只改 opacity」的件（实测 aerbien_3 只命中 11/15 装扮参数）。
⇒ 已加 `getDrawableOpacity` 到快照（`[x, y, opacity]` 三元组），覆盖率升到 13/15。

## 合并规则
```
对每个模型：keys = 探针键 ∪ 产物键
  两边都有的参数 → **下标并集**（任一方测出的驱动件都算）
  只有探针有     → 直接用（通用参数）
  只有产物有     → 直接用（探针漏测的装扮参数）
```
**为什么取并集而不是优先某一方**：两者测的是**不同维度**
（探针比首顶点+opacity，产物探针比全顶点），并集覆盖面最大。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PROBE = os.path.join(ROOT, '.diag', 'param_drawables_probe.json')
PROD = os.path.join(ROOT, 'Output', 'gallery_v2', 'param_drawables.json')
BACKUP = os.path.join(ROOT, '.diag', 'param_drawables_BEFORE_T3.json')
DST = PROD


def main():
    dry = '--write' not in sys.argv

    d = json.load(open(PROBE, encoding='utf-8'))
    prod = json.load(open(PROD, encoding='utf-8'))

    merged = {}
    stats = {'probe_only': 0, 'prod_only': 0, 'both': 0}
    for k in sorted(set(d) | set(prod)):
        a = dict(d.get(k) or {})
        b = dict(prod.get(k) or {})
        out = {}
        for pk in set(a) | set(b):
            if pk in a and pk in b:
                out[pk] = sorted(set(a[pk]) | set(b[pk]))
                stats['both'] += 1
            elif pk in a:
                out[pk] = a[pk]
                stats['probe_only'] += 1
            else:
                out[pk] = b[pk]
                stats['prod_only'] += 1
        if out:
            merged[k] = out

    total = sum(len(v) for v in merged.values())
    print('=' * 84)
    print('任务3 合并结果')
    print('=' * 84)
    print(f'  模型 {len(merged)}   总映射 {total}')
    print(f'  仅探针有 {stats["probe_only"]}   仅产物有 {stats["prod_only"]}   '
          f'两边都有 {stats["both"]}')

    # 自验证：ougen_8 的关键参数
    m = merged.get('ougen_8') or {}
    print(f'\n  ougen_8: {len(m)} 个参数')
    for pn in ('ShoseOff', 'Stock1', 'Stock2', 'Param352', 'Param233',
               'ParamAngleX', 'ParamAngleY', 'Param494'):
        n = len(m.get(pn) or []) if pn in m else -1
        print(f'    {pn:<16} {"缺" if n < 0 else str(n) + " 件"}')

    if dry:
        print('\n  （dry-run，未写盘；加 --write 才写）')
        return 0

    # 备份 + 原子写
    if os.path.isfile(PROD) and not os.path.isfile(BACKUP):
        with open(PROD, 'rb') as f:
            data = f.read()
        with open(BACKUP, 'wb') as f:
            f.write(data)
        print(f'\n  已备份 → {BACKUP}')

    tmp = DST + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(merged, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, DST)
    print(f'  已写 {DST}  ({os.path.getsize(DST) // 1024} KB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
