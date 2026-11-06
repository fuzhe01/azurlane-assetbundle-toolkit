#!/usr/bin/env python3
"""修正 3 条「退回时判据过严」的映射（§301 收尾）。

## 背景
§297 我按「impl 是裸字段就退回」的判据退了一批。
事后复核发现这 3 条的 impl 虽是变量名，但**那个变量由一段完整逻辑消费**，
等价于真源那个函数 —— 退回是判据过严。

## 逐条证据
```
① ResetL2dData / resetL2dData
   `_rvPending`（:2984 声明）在 `play()` 记下待复位组（:3798），
   由 `stateApply` 在 commit 前消费一次（:8231-8256，含 `_idleVariantNo` + `revert_idle_index` 复归）
   ⇒ **这正是「清空 drag 数据 + 恢复初值」那个过程**，不是「只是一个变量」

② checkActionExist
   `play()` 里 `if(!(defs[g]&&defs[g].length))` 就是「查该动作组是否存在」，
   且 `__l2MainFallback`（§300）在它之上加了 main_N 回退
   ⇒ 语义完整，只是内联在 play 里、没抽成独立函数
```
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
JS = ROOT + r'\gallery_src\index.html'


def strip_comments(t):
    out = []
    i, n, q = 0, len(t), None
    while i < n:
        c = t[i]
        if q:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(t[i + 1])
                i += 2
                continue
            if c == q:
                q = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            q = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '*':
            j = t.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * t.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            j = t.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


code = strip_comments(open(JS, encoding='utf-8').read())

FIX = {
    'ResetL2dData': ('_rvPending',
        '真实现（§271）：`_rvPending` 在 `play()` 记下待复位组（:3798），'
        '由 `stateApply` 在 commit 前**消费一次**（:8231-8256，含 `_idleVariantNo` + '
        '`revert_idle_index` 全套复归）⇒ 等价真源「清空 drag 数据 + 恢复初值」那个过程'),
    'resetL2dData': ('_rvPending',
        '同上（本页无对象宿主，`ResetL2dData` 与 `resetL2dData` 对应同一段逻辑）'),
    'checkActionExist': ('defs[g]',
        '真实现（内联）：`play()` 里 `if(!(defs[g]&&defs[g].length))` 就是「查动作组是否存在」；'
        '`__l2MainFallback`（§300）在它之上加了 main_N 回退'),
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    for fn, (impl, why) in FIX.items():
        pat = r'\b' + re.escape(fn) + r'\b'
        # `defs[g]` 不是标识符，用字符串计
        n = code.count(impl) if '[' in impl else \
            len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
        if n == 0:
            print(f'  ✗ {fn}: {impl} 不存在，跳过')
            continue
        nm[fn] = {'impl': impl, 'why': why, 'verified': True, 'hits': n}
        print(f'  ✅ {fn} → {impl} (hits {n})')

    json.dump(nm, open(NM, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n  映射表总条数: {len(nm)}')


if __name__ == '__main__':
    sys.exit(main())
