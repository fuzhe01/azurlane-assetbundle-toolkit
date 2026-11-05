#!/usr/bin/env python3
"""第 1 层复核：区分**判据误报**与**真可疑**。

## 为什么需要这一步
`audit_map_layer1.py` 出 58 条可疑，但其中有明显的误报：
```
· `getItem` / `setItem` 是 **localStorage 的方法**，我的 `^[a-z]+$` 正则把它当成「字段名」
· `localStorage.getItem` 被当成「值」，其实它是方法调用
· `definitions` / `visible` 确实是字段 ⇒ 这条**真可疑**（数据形状 ≠ 机制）
```
## 判定规则（三条，比第 1 层更严）
```
① impl 是**内建方法调用**（getItem/setItem/getParameterIndex/getDrawableIndex…）
   ⇒ 不算「字段」，但**也不能直接算等价** ⇒ 归 A2「API 级等价，需确认语义」
② impl 是**本页自定义函数**（`function foo(` 或 `const foo=(`) ⇒ 可判等价
③ impl 是**裸字段/对象**（param/_tw/dragDown/visible/_rvPending/_dn）⇒ **真可疑，退回**
```
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SUS = ROOT + r'\docs\spec\l2d_map_suspects.json'
JS = ROOT + r'\gallery_src\index.html'
OUT = ROOT + r'\docs\spec\l2d_map_layer2.json'

# 浏览器/第三方 API 方法（可算「API 级等价」，但仍需人工确认语义）
BUILTIN = {
    'getItem', 'setItem', 'removeItem', 'getParameterIndex', 'getParameterValueByIndex',
    'setParameterValueById', 'getParameterValueById', 'getDrawableIndex',
    'getDrawableOpacity', 'getParameterMinimumValue', 'getParameterMaximumValue',
    'getParameterDefaultValue', 'startMotion', 'update', 'find', 'filter', 'map',
}

# 纯字段/对象（一定不是机制等价）
def is_bare_field(impl):
    return impl in ('param', '_tw', 'dragDown', 'visible', 'dragging', '_rvPending',
                    '_dn', '_com', '_paused', 'my.cancelled', 'definitions', 'sk')


def main():
    sus = json.load(open(SUS, encoding='utf-8'))
    suspects = sus.get('suspects', {})

    real_bad, api_level, maybe_ok = [], [], []

    for name, r in suspects.items():
        impl = r['impl']
        reasons = list(r['reasons'])

        # ① 内建 API
        base = impl.split('.')[-1]
        if base in BUILTIN:
            # 去掉「值/字段」类误报理由，保留其它（如时机）
            reasons = [x for x in reasons if '不是函数' not in x and '诊断出口' not in x]
            if not reasons:
                api_level.append((name, impl, '本页用内建 API 完成同一动作（如 localStorage.getItem）'))
            else:
                maybe_ok.append((name, impl, reasons))
            continue

        # ② 裸字段
        if is_bare_field(impl):
            real_bad.append((name, impl, 'impl 是裸字段/对象，不是机制'))
            continue

        # ③ 诊断出口（__l2Xxx 这类）
        if re.match(r'^(__l2|__costume|__L2)', impl):
            # 部分诊断出口确实代理了真实逻辑（如 __l2SavePose 内部真的写 localStorage）
            api_level.append((name, impl, '诊断出口**代理了真实逻辑**（入口在其中，需确认是否等价）'))
            continue

        # ④ 其余：保留原理由
        maybe_ok.append((name, impl, reasons))

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'real_bad': [{'fn': n, 'impl': i, 'why': w} for n, i, w in real_bad],
                   'api_level': [{'fn': n, 'impl': i, 'why': w} for n, i, w in api_level],
                   'maybe': [{'fn': n, 'impl': i, 'reasons': r} for n, i, r in maybe_ok]},
                  f, ensure_ascii=False, indent=1)

    print('=' * 92)
    print('第 1 层复核：区分误报与真可疑')
    print('=' * 92)
    print(f'  输入可疑 {len(suspects)} 条')
    print(f'  ① 真可疑（裸字段/对象，必须退回）: **{len(real_bad)}** 条')
    print(f'  ② API 级等价（需确认语义）      : {len(api_level)} 条')
    print(f'  ③ 其它待判（时机/形态）          : {len(maybe_ok)} 条')
    print()
    print('【① 真可疑清单】')
    for n, i, w in real_bad:
        print(f'  ⊘ {n:<26} → {i:<20} {w}')
    print()
    print('【② API 级等价】')
    for n, i, w in api_level[:14]:
        print(f'  · {n:<26} → {i:<22} {w[:52]}')
    if len(api_level) > 14:
        print(f'  … 另 {len(api_level)-14} 条')
    print()
    print('【③ 其它待判（前 12）】')
    for n, i, r in maybe_ok[:12]:
        print(f'  ? {n:<26} → {i:<20} {"; ".join(r)[:56]}')
    if len(maybe_ok) > 12:
        print(f'  … 另 {len(maybe_ok)-12} 条')
    print()
    print(f'  产物: {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
