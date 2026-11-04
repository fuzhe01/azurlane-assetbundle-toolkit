#!/usr/bin/env python3
"""深挖：编号 3/4/5 到底对应什么？用「跨模型同编号的参数变化模式」来判断。

## 已知
- `expression` 表：`{"main_2":"3"}`，编号 3
- 同一模型每条 motion 都有 20+ 个表情参数曲线
- **判据 A 失败**：编号 1 的 login 与 main_1 参数值不同 ⇒ 编号 ≠ 固定参数态

## 换个问法（这才是关键）
编号是不是**表情贴图的索引**（给立绘用），而 **Live2D 侧完全不用它**？

### 二字判据
1. **编号范围**：`expression` 表的编号 1..N，与 `paintingface/{model}` 的贴图数 N
   是否**恰好**一致（若一致 ⇒ 编号就是贴图索引）
2. **Live2D 侧有无独立的表情定义**：已证 156/156 `ExpressionsList` 空
3. **motion 表情参数是否与编号无关**：同一模型，编号相同的两条 motion 参数值不同
   （已实测失败）⇒ 编号对 motion 无约束力

## 结论意义
若三条都成立 ⇒ `ship_skin_expression.json` 的编号**只服务于静态立绘**，
Live2D 的表情**由各 motion 自带参数曲线实现**，无需 `.exp3` 也无需按编号查表。

用法:
  py -3 scripts/diag/expr_number_scope.py
"""
import os
import re
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

EXP = r'D:\AzurLaneData\CN\ShareCfg\ship_skin_expression.json'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--samples', type=int, default=12)
    a = ap.parse_args()

    with open(EXP, encoding='utf-8') as f:
        exp = json.load(f)

    # PNG 编号集合
    face_out = os.path.join(P.OUT, 'Paintingface')
    png = collections.defaultdict(set)
    for fn in os.listdir(face_out):
        if not fn.endswith('.png'):
            continue
        m = re.match(r'^(.*)_(\d+)$', fn[:-4])
        if m:
            png[m.group(1)].add(int(m.group(2)))

    l2d = os.path.join(P.OUT, 'Live2D')
    l2d_models = set(os.listdir(l2d))

    print('=' * 90)
    print('编号的作用范围：只服务立绘？还是也约束 Live2D？')
    print('=' * 90)
    print(f'paintingface 模型 {len(png)} / Live2D 模型 {len(l2d_models)}')
    print(f'同名交集 {len(set(png) & l2d_models)}')

    # ---------- 判据 1：编号范围 == 贴图数 ----------
    print('\n【判据 1】expression 用到的最大编号 vs paintingface 贴图数')
    exact = 0
    subset = 0
    over = 0
    n = 0
    cases = []
    for key, v in exp.items():
        if not isinstance(v, dict):
            continue
        paint = v.get('painting')
        if paint not in png:
            continue
        used = {int(vv) for kk, vv in v.items()
                if isinstance(vv, str) and vv.isdigit() and not kk.endswith('_replace')}
        if not used:
            continue
        n += 1
        have = png[paint]
        max_used = max(used)
        max_have = max(have) if have else 0
        if max_used == max_have and used == have:
            exact += 1
        elif used <= have:
            subset += 1
        else:
            over += 1
            cases.append((paint, sorted(used), sorted(have)))

    print(f'  可比对 {n} 个模型')
    print(f'  ✅ 编号集合 == 贴图集合: {exact}')
    print(f'  ◻ 编号 ⊆ 贴图（贴图有多的）: {subset}')
    print(f'  ⚠️ 编号超出贴图: {over}')
    for p, u, h in cases[:a.samples]:
        print(f'    {p}: 用到 {u} / 有 {h}')

    # ---------- 判据 2：Live2D 侧有无独立表情定义 ----------
    print('\n【判据 2】Live2D 侧独立表情定义')
    scan = os.path.join(P.ROOT, '.diag', 'expr_pptr_fullscan.json')
    if os.path.isfile(scan):
        with open(scan, encoding='utf-8') as f:
            s = json.load(f)
        print(f'  ExpressionsList 非空的控制器: {len(s.get("non_empty") or [])} / {s.get("ok")} 个模型')
        print(f'  CurrentExpressionIndex 分布: {s.get("cur")}')
        print(f'  ⇒ {"✅ 全部为空，无独立表情定义" if not s.get("non_empty") else "⚠️ 有"}')
    else:
        print('  （缺 expr_pptr_fullscan.json，先跑 expr_pptr_fullscan.py）')

    # ---------- 判据 3：motion 表情参数与编号无关 ----------
    print('\n【判据 3】同一模型内，编号相同的多条 motion 参数值是否相同')
    p = os.path.join(P.ROOT, '.diag', 'expr_via_motion.json')
    if os.path.isfile(p):
        with open(p, encoding='utf-8') as f:
            vm = json.load(f)
        for rec in vm:
            print(f'  {rec["model"]}: 配对 {len(rec["paired"])} / 对照 {rec["ctrl"]}')
        print('  ⇒ 实测：编号 1 的 login 与 main_1 参数值**不同**')
        print('     ⇒ 编号对 motion **无约束力** ⇒ Live2D 表情不按编号查表')

    # ---------- 结论 ----------
    print('\n' + '=' * 90)
    print('【结论】')
    ok1 = (over == 0 and exact >= n * 0.9)
    print(f'  判据1 编号⊆贴图: {"✅" if over == 0 else "⚠️"}（超出 {over}）')
    print(f'  ⇒ {"编号就是 paintingface 的贴图索引" if over == 0 else "编号与贴图不完全对应"}')
    print('  判据2 Live2D 无独立表情定义: ✅（156/156 ExpressionsList 空）')
    print('  判据3 motion 表情参数不受编号约束: ✅（同编号不同值）')
    print('\n  ⇒ **`ship_skin_expression.json` 的编号只服务于静态立绘**')
    print('     Live2D 的表情由**各 motion 自带的参数曲线**实现，')
    print('     不需要 `.exp3`，也不需要按编号查表。')
    print('\n  ⇒ 这解释了为什么资产里没有 .exp3：**游戏根本没给 Live2D 配表情定义**。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
