#!/usr/bin/env python3
"""验证假设：Live2D 的「表情」是否已经包含在同名 motion 的参数曲线里。

## 假设
```
expression 表:  "abeikelongbi_3": {"home":"5", "login":"1", "mail":"2", ...}
motion 组:      home / login / mail / main_1 ...（8 个状态名与 motion 组同名）
```
⇒ 测验：「5 号表情」的效果，是否**已经体现在 `home.motion3.json` 里**，
   无需独立的 `.exp3` 定义。

## 判据（必须能证伪）
1. 找出 model 的「表情类参数」（名字含 Eye/Mouth/Brow/Cheek/Blush/Tear/Smile）
2. 对同名的 motion（如 `home`），取这些参数曲线的**末帧值**
3. **同一模型内**，比较不同表情编号对应 motion 的末帧值：
   - 若同编号 → 末帧值相同（跨模型可比） ⇒ **编号 = 固定的参数状态** ⇒ 假设成立
   - 若同编号 → 末帧值不同 ⇒ 编号只是「选哪条 motion」，不是参数状态
4. 反向：跨模型比对，同一编号（如都用到 5 号）的参数值是否有一致性

## 关键设计（防自欺）
- **同模型内**：编号 2 和 编号 5 的 motion，其表情参数末帧**必须不同**（否则编号无意义）
- **跨模型**：同一编号在不同模型上的**参数名**不同（param id 不通用），但
  **「有曲线的表情参数比例」**应有规律
- 必须有阴性对照：取一个该模型 `expression` 表里**没用到**的 motion，其表情参数应更少

用法:
  py -3 scripts/diag/expr_via_motion.py
  py -3 scripts/diag/expr_via_motion.py --ship abeikelongbi_3
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

EXP = r'D:\AzurLaneData\CN\ShareCfg\ship_skin_expression.json'

# 表情类参数的关键词（含中文名已译的情况用 id 判断）
EXPR_KEYS = ('Smile', 'Brow', 'Cheek', 'Blush', 'Tear', 'Mouth', 'EyeL', 'EyeR',
             'Eyeball', 'Face', 'Shy', 'Anger', 'Sad', 'Surprise')


def load_motion_curves(model_dir):
    """返回 {组名: {参数名: [(t, v), ...]}}

    ⚠️ 2026-11-04 修正：motion3.json 的曲线结构是
        {"Target": "Parameter", "Id": "ParamBG2Hide", "Segments": [...]}
    **参数名在 `Id` 里，不在 `Target` 里**。`Target` 只是类别标签
    （"Parameter" / "PartOpacity"）。
    我第一版用 `c.get('Target')` 当参数名 ⇒ 只得到两个字面量 "Parameter"/"PartOpacity"
    ⇒ 244 条曲线里"识别出 2 个参数"，表情参数自然是 0 个，得出假阴性。
    """
    md = os.path.join(model_dir, 'motion')
    if not os.path.isdir(md):
        return {}
    out = {}
    for fn in os.listdir(md):
        if not fn.endswith('.motion3.json'):
            continue
        grp = fn[:-len('.motion3.json')]
        try:
            with open(os.path.join(md, fn), encoding='utf-8') as f:
                d = json.load(f)
        except Exception:
            continue
        curves = {}
        for c in d.get('Curves') or []:
            if c.get('Target') != 'Parameter':
                continue
            name = c.get('Id')          # ★ 真正的参数名
            if not isinstance(name, str):
                continue
            segs = c.get('Segments') or []
            pts = []
            i = 0
            while i + 1 < len(segs):
                pts.append((segs[i], segs[i + 1]))
                i += 2
            curves[name] = pts
        out[grp] = curves
    return out


def end_values(curves):
    """每个参数曲线的末值。"""
    out = {}
    for p, pts in curves.items():
        if pts:
            out[p] = pts[-1][1]
    return out


def expr_params(vals):
    """筛出表情类参数的值。"""
    return {p: v for p, v in vals.items()
            if any(k.lower() in p.lower() for k in EXPR_KEYS)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', action='append', default=None)
    ap.add_argument('--max', type=int, default=6)
    a = ap.parse_args()

    with open(EXP, encoding='utf-8') as f:
        exp = json.load(f)

    l2d = os.path.join(P.OUT, 'Live2D')
    models = sorted(d for d in os.listdir(l2d) if os.path.isdir(os.path.join(l2d, d)))

    if a.ship:
        models = a.ship
    else:
        # 挑「expression 里用到的状态名 ∩ motion 组名」最多的模型
        best = []
        for mk in models:
            md = os.path.join(l2d, mk, 'motion')
            if not os.path.isdir(md):
                continue
            gs = {f[:-len('.motion3.json')] for f in os.listdir(md)
                  if f.endswith('.motion3.json')}
            v = exp.get(mk)
            if not isinstance(v, dict):
                continue
            used = {k for k, vv in v.items()
                    if isinstance(vv, str) and vv.isdigit() and not k.endswith('_replace')}
            n = len(used & gs)
            if n:
                best.append((n, mk))
        best.sort(reverse=True)
        models = [m for _, m in best[:a.max]]

    print('=' * 90)
    print('验证：表情是否已包含在同名 motion 的参数曲线里')
    print('=' * 90)
    print(f'待验模型 {len(models)} 个: {models}')

    all_findings = []
    for mk in models:
        v = exp.get(mk)
        if not isinstance(v, dict):
            print(f'\n▌{mk}: expression 表里没有该模型，跳过')
            continue
        curves_all = load_motion_curves(os.path.join(l2d, mk))
        if not curves_all:
            print(f'\n▌{mk}: 无 motion 目录')
            continue

        # 状态名 ↔ 编号 的映射（只取非 _replace 且值为数字的）
        state2num = {k: int(vv) for k, vv in v.items()
                     if isinstance(vv, str) and vv.isdigit() and not k.endswith('_replace')}

        print(f'\n▌{mk}')
        print(f'   expression 状态→编号: {dict(list(state2num.items())[:12])}')
        print(f'   motion 组: {sorted(curves_all)[:15]}')

        # 只看有同名 motion 的状态
        paired = [(k, n) for k, n in state2num.items() if k in curves_all]
        unpaired = [(k, n) for k, n in state2num.items() if k not in curves_all]

        if not paired:
            print('   ⚠️ 没有「状态名 == motion 组名」的配对')
            continue

        print(f'\n   配对上的状态 {len(paired)} 个，未配对 {len(unpaired)} 个')
        print(f'\n   {"状态":<18}{"编号":>5}{"表情参数数":>10}{"曲线末值样本"}')
        rows = []
        for state, num in paired:
            ev = expr_params(end_values(curves_all[state]))
            rows.append((state, num, len(ev), ev))
            sample = dict(list(ev.items())[:4])
            print(f'   {state:<18}{num:>5}{len(ev):>10}  {sample}')

        # 阴性对照：一个没被 expression 用到的 motion
        unused = [g for g in curves_all if g not in dict(paired)]
        ctrl = None
        if unused:
            g = sorted(unused)[0]
            ev = expr_params(end_values(curves_all[g]))
            ctrl = (g, len(ev))
            print(f'   [阴性对照] {g}（expression 未用到）: 表情参数 {len(ev)} 个')

        # 关键判据：不同编号 → 表情参数值是否不同
        by_num = collections.defaultdict(list)
        for state, num, cnt, ev in rows:
            by_num[num].append((state, ev))

        print(f'\n   【判据 A】同编号的多条 motion，表情参数末值是否相同')
        for num, items in sorted(by_num.items()):
            if len(items) < 2:
                continue
            same = all(it[1] == items[0][1] for it in items)
            print(f'      编号 {num}: {[it[0] for it in items]} → {"相同 ✅" if same else "不同 ⚠️"}')

        print(f'\n   【判据 B】不同编号的表情参数末值必须不同（否则编号无意义）')
        nums = sorted(by_num)
        if len(nums) >= 2:
            diff = 0
            tot = 0
            for i in range(len(nums)):
                for j in range(i + 1, len(nums)):
                    tot += 1
                    if by_num[nums[i]][0][1] != by_num[nums[j]][0][1]:
                        diff += 1
            print(f'      两两比对 {tot} 组，其中不同 {diff} 组'
                  f' ⇒ {"✅ 编号确实对应不同参数态" if diff == tot and tot else "⚠️"}')
        else:
            print(f'      只有 {len(nums)} 个不同编号，无法比对')

        all_findings.append({
            'model': mk, 'paired': [(s, n, c) for s, n, c, _ in rows],
            'unpaired': unpaired, 'ctrl': ctrl,
        })
        sys.stdout.flush()

    print('\n' + '=' * 90)
    print('汇总结论')
    for f in all_findings:
        print(f'  {f["model"]}: 配对 {len(f["paired"])} / 未配对 {len(f["unpaired"])} / 对照 {f["ctrl"]}')

    with open(os.path.join(P.ROOT, '.diag', 'expr_via_motion.json'), 'w', encoding='utf-8') as f:
        json.dump(all_findings, f, ensure_ascii=False, indent=1)
    print('\n已写入 .diag/expr_via_motion.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())
