#!/usr/bin/env python3
"""审计 `skip` 的正当性 —— 防止「把待办归 skip 来抬高覆盖率」。

## 为什么必须审（这是我自己反复警告过的形态）
```
§297 的分母是 188，skip 49
§301 的分母变成 150，skip 87
⇒ 覆盖率从 61.2% 跳到 95.3%，但**新增的 38 条 skip 里有多少是真的不该 port？**
```
## 判据（每条 skip 必须能归到以下**具体一类**）
```
dead    真源死代码（有恒真短路 / 空函数体 / 无赋值）
nohost  无对象宿主（真源是 OOP 方法，本页是过程式）
ui      UI 层（l2dboundsui 边界框组件）
scene   场景差异（商店 / BGM / Arm32 / 小游戏 / 排序层级）
none    真源本身是空实现
```
**归不到任何一类的 ⇒ 必须退回 todo。**
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

CATS = {
    'dead': ['死代码', '恒真短路', '空函数体', '无赋值'],
    'nohost': ['无对象宿主', '过程式'],
    'ui': ['l2dboundsui', 'UI 组件', '边界框', '不还原该 UI'],
    'scene': ['商店', 'BGM', 'Arm32', '小游戏', '排序', '场景差异'],
    'none': ['真源本身是空', '空实现'],
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    ok, bad = [], []
    for fn, v in sorted(nm.items()):
        if v.get('kind') != 'skip':
            continue
        why = v.get('why') or ''
        cat = None
        for c, kws in CATS.items():
            if any(k in why for k in kws):
                cat = c
                break
        if cat:
            ok.append((fn, cat, why))
        else:
            bad.append((fn, why))

    print('=' * 96)
    print(f'skip 正当性审计（共 {len(ok)+len(bad)} 条 skip）')
    print('=' * 96)
    from collections import Counter
    cc = Counter(c for _, c, _ in ok)
    print(f'\n  ✅ 可归类: {len(ok)} 条')
    for c, n in cc.most_common():
        print(f'      {c:<8} {n:>3} 条')
    print(f'\n  ❌ 归不到任何一类（**必须退回 todo**）: {len(bad)} 条')
    for fn, why in bad:
        print(f'      · {fn}: {why[:80]}')
    print()
    print('=' * 96)
    print(f'  ⇒ {"✅ 全部 skip 有据" if not bad else f"✗ {len(bad)} 条 skip 没有依据"}')
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())
