#!/usr/bin/env python3
"""下一步取证：立绘当前固定用「1 号表情」，而真源说每个状态该用不同编号。

## 现状（读 compose_paintings_v2.py 得到）
```
FACE_DEFAULT = os.environ.get("FACE_DEFAULT", "1")      # ← 默认写死 "1"
fx = paintingface_face(bundle, FACE_DEFAULT if face_override is None else face_override)
```
⇒ **所有立绘都用 1 号表情**，13959 张贴图里只用到每个模型的一张。

## 真源
`ship_skin_expression.json`：`{"abeikelongbi_3": {"battle":"4", "touch2":"1", "main_2":"3", ...}}`
⇒ 「什么状态用几号」是有权威答案的。

## 本脚本要回答（R1 影响面盘点）
1. 有多少立绘会因「改用真源默认表情」而**画面变化**
2. 若「默认状态」用几号？—— `expression` 表的 `default` 字段（多数为空）
3. 变化率是多少（|Δ| 是否 >10%）

## 判据
- 若 `default` 字段大面积非空 ⇒ 有明确的「默认表情」，可直接换
- 若全空 ⇒ 只能按状态选，而静态立绘没有「状态」概念 ⇒ **不宜盲目改**

用法:
  py -3 scripts/diag/paintings_face_impact.py
"""
import os
import re
import sys
import json
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

EXP = r'D:\AzurLaneData\CN\ShareCfg\ship_skin_expression.json'
FACE_OUT = os.path.join(P.OUT, 'Paintingface')


def main():
    with open(EXP, encoding='utf-8') as f:
        exp = json.load(f)

    # PNG 编号
    png = collections.defaultdict(set)
    if os.path.isdir(FACE_OUT):
        for fn in os.listdir(FACE_OUT):
            if not fn.endswith('.png'):
                continue
            m = re.match(r'^(.*)_(\d+)$', fn[:-4])
            if m:
                png[m.group(1)].add(int(m.group(2)))

    print('=' * 88)
    print('立绘表情：当前固定 1 号 vs 真源状态表（影响面盘点）')
    print('=' * 88)
    print(f'paintingface 模型 {len(png)} 个')
    print(f'expression 表 {len(exp)} 条')

    # ---------- 1. default 字段填充率 ----------
    n = 0
    n_default_filled = 0
    default_vals = collections.Counter()
    for v in exp.values():
        if not isinstance(v, dict):
            continue
        n += 1
        dv = v.get('default')
        if isinstance(dv, str) and dv.strip():
            n_default_filled += 1
            default_vals[dv] += 1

    print(f'\n【1】`default` 字段（"默认表情"的候选真源）')
    print(f'  expression 条目 {n}')
    print(f'  default 非空 {n_default_filled} ({n_default_filled/max(1,n)*100:.1f}%)')
    print(f'  取值分布 {default_vals.most_common(8)}')

    # ---------- 2. 若改用 1 号以外的表情，多少模型会变 ----------
    print(f'\n【2】若改用「真源里最常用的编号」而非固定 1 号')
    used = collections.Counter()
    for v in exp.values():
        if not isinstance(v, dict):
            continue
        for kk, vv in v.items():
            if kk.endswith('_replace') or not isinstance(vv, str):
                continue
            if vv.isdigit():
                used[int(vv)] += 1
    print(f'  全库编号使用频次: {used.most_common(10)}')
    top = used.most_common(1)[0][0] if used else 1
    print(f'  最常用编号 = {top}')

    changed = 0
    same = 0
    for model, nums in png.items():
        # 当前用 1 号；若 1 号不存在则本来就用不了
        if 1 in nums:
            if top != 1 and top in nums:
                changed += 1
            else:
                same += 1
    print(f'  若把默认从 1 号改为 {top} 号：')
    print(f'    画面会变的模型 {changed}')
    print(f'    不变的模型     {same}')
    if png:
        pct = changed / len(png) * 100
        print(f'    变化率 {pct:.1f}%  '
              f'{"⚠️ 超过 10%，需用户确认" if pct > 10 else "✅ 在 10% 内"}')

    # ---------- 3. 1 号是否总是存在 ----------
    print(f'\n【3】1 号表情的覆盖')
    has1 = sum(1 for ns in png.values() if 1 in ns)
    print(f'  有 1 号的模型 {has1}/{len(png)} ({has1/max(1,len(png))*100:.1f}%)')

    # ---------- 4. 结论 ----------
    print('\n' + '=' * 88)
    print('【结论口径】')
    if n_default_filled < n * 0.1:
        print(f'  ⚠️ `default` 字段仅 {n_default_filled}/{n} 非空 ⇒ **没有权威的"默认表情"**')
        print('  ⇒ 静态立绘没有"状态"概念，强行按某个状态选表情**缺乏真源依据**')
        print('  ⇒ 建议：不改默认行为（保持 1 号），但把「按状态换脸」做成**可选功能**')
        print('     （用户浏览立绘时可手动切换表情，而不是改默认产物）')
    else:
        print(f'  `default` 字段 {n_default_filled}/{n} 非空 ⇒ 有权威默认值，可考虑换入')

    # ---------- 5. 产物现状 ----------
    print(f'\n【5】当前产物')
    pf = os.path.join(P.OUT, 'Paintingface')
    if os.path.isdir(pf):
        print(f'  Output/Paintingface {len(os.listdir(pf))} 个文件')
    print(f'  FACE_DEFAULT 环境变量: {os.environ.get("FACE_DEFAULT", "(未设，默认 1)")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
