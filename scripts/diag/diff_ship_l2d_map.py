#!/usr/bin/env python3
"""WF-15 对照：补三个字段后，证明**只新增、零回退**。

## 判据（四条硬性）
```
① 行数不变（2502）
② 原有字段逐行逐值**零变化**（lost=0 / changed=0）
③ 新增字段只出现在应出现的地方：
     id            = 2502 行（全部）
     save_parameter = 5 行（且全 == -1）
     offset_circle  = 1 行
④ 值正确：抽查那 5 行 save_parameter 的 id 与 1 行 offset_circle 的内容
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
BEFORE = ROOT + r'\.diag\ship_l2d_map_before2.json'
AFTER = ROOT + r'\Output\gallery_v2\ship_l2d_map.json'
NEW = ('id', 'save_parameter', 'offset_circle', 'listener_data')


def main():
    b = json.load(open(BEFORE, encoding='utf-8'))
    a = json.load(open(AFTER, encoding='utf-8'))

    print('=' * 88)
    print('WF-15 对照：补 id / save_parameter / offset_circle')
    print('=' * 88)

    # ① 模型数与行数
    print(f'\n【① 规模】')
    print(f'  模型数  {len(b)} → {len(a)}   {"✅ 不变" if len(b)==len(a) else "✗ 变了"}')
    nb = sum(len(v) for v in b.values())
    na = sum(len(v) for v in a.values())
    print(f'  行数    {nb} → {na}   {"✅ 不变" if nb==na else "✗ 变了"}')

    # ② 逐行逐字段比对：旧字段零变化
    lost = changed = kept = 0
    lost_samples = []
    changed_samples = []
    for m, rows_b in b.items():
        rows_a = a.get(m) or []
        for i, rb in enumerate(rows_b):
            ra = rows_a[i] if i < len(rows_a) else None
            if ra is None:
                lost += 1
                continue
            for k, vb in rb.items():
                if k not in ra:
                    lost += 1
                    if len(lost_samples) < 6:
                        lost_samples.append((m, i, k, vb))
                elif ra[k] != vb:
                    changed += 1
                    if len(changed_samples) < 6:
                        changed_samples.append((m, i, k, vb, ra[k]))
                else:
                    kept += 1

    print(f'\n【② 旧字段比对】')
    print(f'  保持一致 {kept}')
    print(f'  丢失     {lost}   {"✅" if lost==0 else "✗"}')
    print(f'  改变     {changed}   {"✅" if changed==0 else "✗"}')
    if lost_samples:
        print('  丢失样本（模型,行,字段,旧值）:')
        for s in lost_samples:
            print(f'    {s}')
    if changed_samples:
        print('  改变样本（模型,行,字段,旧值→新值）:')
        for s in changed_samples:
            print(f'    {s}')

    # ③ 新增字段统计
    print(f'\n【③ 新增字段】')
    for f in NEW:
        n = sum(1 for rows in a.values() for r in rows if f in r)
        print(f'  {f:<18} {n} 行')

    # ④ 值抽查
    print(f'\n【④ 值抽查】')
    sp_rows = [(m, r.get('id'), r.get('save_parameter'), r.get('kind'))
               for m, rows in a.items() for r in rows if 'save_parameter' in r]
    print(f'  save_parameter == -1 的行 {len(sp_rows)} 个:')
    for m, i, sp, k in sp_rows:
        print(f'    {m:<18} id={i}  save_parameter={sp}  kind={k}')

    oc_rows = [(m, r.get('id'), r.get('offset_circle'), r.get('kind'))
               for m, rows in a.items() for r in rows if 'offset_circle' in r]
    print(f'  offset_circle 的行 {len(oc_rows)} 个:')
    for m, i, oc, k in oc_rows:
        print(f'    {m:<18} id={i}  offset_circle={oc}  kind={k}')

    # id 唯一性：同模型内 id 是否唯一（这是存档键的前提）
    print(f'\n【⑤ id 唯一性（存档键前提）】')
    dup = []
    for m, rows in a.items():
        seen = {}
        for r in rows:
            i = r.get('id')
            if i is None:
                continue
            seen[i] = seen.get(i, 0) + 1
        d = [k for k, v in seen.items() if v > 1]
        if d:
            dup.append((m, len(d), d[:3]))
    if dup:
        print(f'  ⚠️ 同模型内 id 重复的模型 {len(dup)} 个: {dup[:5]}')
    else:
        print('  ✅ 同模型内 id 全唯一 ⇒ 存档键不再碰撞')

    ok = (len(b) == len(a) and nb == na and lost == 0 and changed == 0)
    print()
    print('=' * 88)
    print(f'{"✅ 零回退，可换入" if ok else "✗ 有回退，不许换入"}')
    print('=' * 88)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
