#!/usr/bin/env python3
"""§374 查剩余 52 条缺失引用（覆盖率 99.5% → 目标 100%）。

## 现状
```
check_cv_progress.py：引用覆盖率 11102/11154 = **99.5%**
⇒ 还缺 **52 条**路径
而 fill_cv_by_pkg.py 报「361/361 = 100%」
⇒ **两个脚本的分母不同**！必须查清哪个对
```

## 两种分母的差异（猜测）
```
A. check_cv_progress：把 l2d + tap 的所有值**逐个路径**当引用（11154 条，含重复）
B. fill_cv_by_pkg：只数**包号**（361 个），不看具体文件名
⇒ 包号全有 ≠ 每个文件名都有
⇒ **B 的 100% 是包级覆盖，A 的 99.5% 是文件级覆盖**
```

## 本脚本要列出那 52 条具体是哪些
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'skin_voice.json')


def main():
    mp = json.load(open(MAP, encoding='utf-8'))
    refs = set()
    for sk, v in mp.items():
        if not isinstance(v, dict):
            continue
        for arr in (v.get('l2d') or {}).values():
            if isinstance(arr, list):
                for p in arr:
                    refs.add(str(p))
            elif isinstance(arr, str):
                refs.add(arr)
        for p in (v.get('tap') or {}).values():
            if isinstance(p, str):
                refs.add(p)

    missing = []
    for p in sorted(refs):
        fp = os.path.join(ROOT, 'Output', p.replace('/', os.sep))
        if not os.path.isfile(fp):
            missing.append(p)

    print('=' * 74)
    print('§374 剩余缺失引用')
    print('=' * 74)
    print(f'  去重引用总数 : {len(refs)}')
    print(f'  **缺失文件   : {len(missing)}**')
    print(f'  覆盖率       : {len(refs)-len(missing)}/{len(refs)} = '
          f'{(len(refs)-len(missing))/max(1,len(refs))*100:.2f}%')

    if missing:
        print('\n=== 缺失清单（全列）===')
        for p in missing:
            print(f'  {p}')
        # 按包号归类
        import re
        import collections
        bycv = collections.Counter()
        for p in missing:
            m = re.search(r'cv-(\d+)/', p)
            bycv[m.group(1) if m else '(无包号)'] += 1
        print(f'\n=== 按包号归类 ===')
        for cv, n in bycv.most_common():
            print(f'  cv-{cv}: {n} 条')
    return 0


if __name__ == '__main__':
    sys.exit(main())