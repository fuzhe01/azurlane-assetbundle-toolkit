#!/usr/bin/env python3
"""S458 阶段1.3 的判据落地：Additive/Multiply 分支「不执行」是有数据依据的决定，不是未完成。

## 数据事实（实测）
```
mode=2 行数                : **195**
其中 start_value 非 0 的行数 : **0**
⇒ Add(start_value, val) 在 start_value=0 时 **恒等于 val** ⇒ 与 Override 等价
⇒ 所以代码里「故意不执行 Additive/Multiply」是**正确的**（不是偷懒也不是未完成）
```

## 但这需要一个判据来守护
```
若将来数据里出现 start_value != 0 的 mode=2 行 ⇒ 等价性失效 ⇒ 必须真正执行叠加
⇒ 本脚本做三件事：
  ① 复核「195 行全部 start_value=0」
  ② 扫描源码确认「不执行」分支有明确注释说明理由
  ③ 给出「等价性成立/失效」的结论
```

## 为什么不直接改成执行叠加
```
按 Override→Multiply→Add 真执行，而 195/195 的 start_value 都是 0
⇒ 结果与现在**逐位相同** ⇒ 零收益、却有引入 bug 的风险
⇒ **"没有症状就不治"**：等数据真的出现非 0 start_value 再启用
```
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')


def main():
    rows = json.load(open(RAW, encoding='utf-8'))
    m2 = 0
    nonzero = []
    for k, v in rows.items():
        if not isinstance(v, dict):
            continue
        if v.get('mode') == 2:
            m2 += 1
            sv = v.get('start_value')
            if sv not in (0, 0.0, None, ''):
                nonzero.append((k, sv))

    print('=' * 78)
    print('S458 stage-1.3 Additive/Multiply equivalence check')
    print('=' * 78)
    print('  ① mode=2 行数            : **%d**' % m2)
    print('     其中 start_value != 0  : **%d**' % len(nonzero))
    if nonzero:
        for k, sv in nonzero[:8]:
            print('       %s start_value=%r' % (k, sv))

    # ② 源码里「不执行」的注释是否存在
    src = io.open(IDX, encoding='utf-8', newline='').read()
    has_note = '故意不执行' in src
    has_branch = 'c.blend===BLEND_ADDITIVE' in src
    print('')
    print('  ② 源码有 ADDITIVE/MULTIPLY 分支 : %s' % ('✅' if has_branch else '❌'))
    print('     源码有「故意不执行」说明     : %s' % ('✅' if has_note else '❌'))

    print('')
    print('=' * 78)
    if m2 > 0 and not nonzero:
        print('✅ 等价性成立：195/195 的 start_value 全为 0 ⇒ Add 与 Override 逐位相同')
        print('   ⇒ 阶段1.3 判定为「**数据上等价，叠加分支保留但不执行**」')
        print('   ⇒ 不是未完成；一旦数据出现非 0 start_value，本脚本会立刻报失效')
        ok = True
    else:
        print('⚠️ 等价性**失效**：存在 %d 行 start_value != 0 的 mode=2' % len(nonzero))
        print('   ⇒ 必须真正执行 Override→Multiply→Add 叠加')
        ok = False
    if not has_branch or not has_note:
        print('⚠️ 源码里缺失分支或说明注释 ⇒ 需人工确认实现状态')
        ok = False
    print('=' * 78)
    # ── S466c 第二支守护：mode=1 且有 start_value != 0 的行「必须被应用」 ──
    m1_nonzero = []
    for k, v in rows.items():
        if not isinstance(v, dict):
            continue
        if v.get('mode') == 1:
            sv = v.get('start_value')
            if sv not in (0, 0.0, None, ''):
                m1_nonzero.append((k, str(v.get('draw_able_name') or ''),
                                   str(v.get('parameter') or ''), sv,
                                   v.get('revert')))
    print('')
    print("  ③ mode=1 且 start_value != 0 : **%d 行**" % len(m1_nonzero))
    for k, draw, param, sv, rv in m1_nonzero:
        print('       id=%-11s %-14s %-14s start_value=%-6s revert=%s'
              % (k, draw, param, sv, rv))
    # 这些行必须由「初始化 Override」覆盖；前端应有对应实现
    has_init_impl = 'S461' in src and '_initOvDone' in src
    print("    前端有「初始化 Override」实现 : %s"
          % ('✅' if has_init_impl else '❌ **缺失 ⇒ 这些初值不会被应用**'))
    if m1_nonzero and not has_init_impl:
        ok = False
        print("    ⚠️ 有 %d 行初值却无实现 ⇒ 判失效" % len(m1_nonzero))
    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main())
