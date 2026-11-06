#!/usr/bin/env python3
"""§372 诊断：`--all` 下 `need` 只有 179 包（而源包 2795 个）的**逐层原因**。

## 现状
```
源 cue/cv-*.b      : **2795** 个
--all 跑完后 need  : **179** 个包被定位
⇒ 2616 个源包**从未被任何皮肤定位到**
```

## `resolve()` 的定位判据（`pick()`）
```
hit = [t for t in rows_l.get(cand, []) if t[0] in banks and t[1] is not None]
⇒ 三个条件都要满足：
  ① 该候选名在皮肤表里有行（rows_l.get(cand)）
  ② 该行的包号 t[0] 在 banks（磁盘上有 cv-<t[0]>.b）
  ③ 该行的档位 t[1] 不是 None（能算出来）
```

## 本脚本要分层量化（每层都是"如果补上，能多定位多少包"）
```
第 1 层：全部皮肤逐个数，看 pick() 返回什么
第 2 层：把「无解」按原因分类：
   A 皮肤表里完全没有这个名字（连剥后缀也没有）
   B 有行但包不在磁盘（缺 cv-*.b）
   C 有行、包在盘、但档位算不出（t[1] is None）
第 3 层：2795 个源包里，有多少**根本没有对应的皮肤行**
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    import extract_cv_voice as E

    rows = E.load_skin_rows()
    banks = E.banks_on_disk()
    keys = E.gallery_keys()
    print(f'皮肤 key 总数 : {len(keys)}')
    print(f'皮肤表行数     : {len(rows)}')
    print(f'磁盘源包数     : {len(banks)}')

    res, miss = E.resolve(keys, rows, banks)
    need = sorted({e['cv'] for e in res.values()})
    print(f'\n可定位皮肤     : {len(res)}')
    print(f'无解皮肤       : {len(miss)}')
    print(f'需解码包       : {len(need)}')
    print(f'覆盖源包比例   : {len(need)} / {len(banks)} = '
          f'{len(need)/max(1,len(banks))*100:.1f}%')

    # 按 src 分类
    import collections
    src = collections.Counter(e['src'] for e in res.values())
    print(f'\n定位来源分布   : {dict(src)}')

    # 无解皮肤逐层归因
    rows_l = {p.lower(): v for p, v in rows.items()}
    buckets = {'A_无行': 0, 'B_包不在盘': 0, 'C_档位None': 0, 'D_有行有包有档位但仍无解': 0}
    samples = {k: [] for k in buckets}
    for k in miss if isinstance(miss, list) else []:
        kl = str(k).lower()
        cands = E.row_candidates(kl)
        has_any_row = False
        has_bank = False
        has_tier = False
        for cand in cands:
            rr = rows_l.get(cand)
            if rr:
                has_any_row = True
                for t in rr:
                    if t[0] in banks:
                        has_bank = True
                        if t[1] is not None:
                            has_tier = True
        if not has_any_row:
            b = 'A_无行'
        elif not has_bank:
            b = 'B_包不在盘'
        elif not has_tier:
            b = 'C_档位None'
        else:
            b = 'D_有行有包有档位但仍无解'
        buckets[b] += 1
        if len(samples[b]) < 5:
            samples[b].append(k)

    print('\n=== 无解皮肤逐层归因 ===')
    for b, n in buckets.items():
        print(f'  {b:26s} {n}')
        if samples[b]:
            print(f'      例: {samples[b]}')

    # 2795 源包里有多少从未被定位
    unused = sorted(set(banks) - set(need))
    print(f'\n=== 从未被任何皮肤定位的源包 ===')
    print(f'  {len(unused)} / {len(banks)} = {len(unused)/max(1,len(banks))*100:.1f}%')
    print(f'  前 10 个包号: {unused[:10]}')

    # 这些未用的包里，有没有确实含音频的（抽样 3 个 probe）
    print(f'\n=== 抽样验证未用包是否真有音频（前 3 个）===')
    for cv in unused[:3]:
        try:
            import tempfile
            with tempfile.TemporaryDirectory(dir=E.DIAG) as tmp:
                names = sorted(E.decode_bank(banks[cv], tmp))
            print(f'  cv-{cv}: 解出 {len(names)} 个 cue，前 5: {names[:5]}')
        except Exception as ex:
            print(f'  cv-{cv}: 解码失败 {str(ex)[:80]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())