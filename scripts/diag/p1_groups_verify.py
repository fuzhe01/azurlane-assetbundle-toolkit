#!/usr/bin/env python3
"""P1 核对：真源 EyeBlink/LipSync 名单 vs 我们产物 model3 的 Groups。

## 背景（本轮已确认的事实）

`p1_eyeblink_truth2.py` 全量 264 模型取证结果：
```
BlendMode/EyeOpening 分布: {(2, 1.0): 39}      ← 39/39 全同
EyeBlink 与硬编码不一致: 0 / 264
LipSync  与硬编码不一致: 0 / 264
```
⇒ `fix_model3.py` 硬编码的 `('ParamEyeLOpen','ParamEyeROpen')` / `'ParamMouthOpenY'`
**恰好就是真源**。

## 本脚本回答的最后一个问题

真源里只有 **39/264** 模型有 `CubismEyeBlinkParameter`。
而我们 `fix_model3.py` 是「**扫 moc3 里有没有这些参数名**，有就建组」——
不看组件。⇒ 那 225 个没有组件的模型，我们照样建了 Groups.EyeBlink。

**这是不是一个错？** 两种可能：
- 游戏里这 225 个模型**确实眨眼**（组件只是 Unity 侧的开关，参数在 moc3 里有就生效）
- 游戏里它们**不眨眼**（组件缺失 = 真不启用）

⇒ 必须用**产物数据 + 现有闸门**判定，不能靠推理。

## 判据（两条独立证据）
1. 对 39 个「真源有组件」的模型：我们的 Groups 必须与真源名单一致（已有结论：0 不一致 ✅）
2. 对 225 个「无组件」的模型：看 moc3 里到底有没有 `ParamEyeLOpen` / `ParamEyeROpen`
   - **有** ⇒ 参数存在，建组是合理的（组件只是 Unity 编排层，web 端无此层）
   - **没有** ⇒ 我们不该建组（build 时 moc3 查不到就不会建，是安全的）

用法:
  py -3 scripts/diag/p1_groups_verify.py
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    a = ap.parse_args()

    l2d = os.path.join(P.OUT, 'Live2D')
    models = sorted(d for d in os.listdir(l2d)
                    if os.path.isdir(os.path.join(l2d, d)))
    truth = {}
    tp = os.path.join(P.ROOT, '.diag', 'p1_eyeblink_truth2.json')
    if os.path.exists(tp):
        with open(tp, encoding='utf-8') as f:
            truth = json.load(f)

    print('=' * 90)
    print(f'Groups 核对：真源名单 vs 产物（{len(models)} 模型）')
    print('=' * 90)

    stats = collections.Counter()
    mismatch_eye, mismatch_lip = [], []
    both_present_but_ours_missing = []

    for mk in models:
        m3 = os.path.join(l2d, mk, mk + '.model3.json')
        if not os.path.isfile(m3):
            stats['无 model3'] += 1
            continue
        try:
            with open(m3, encoding='utf-8') as f:
                d3 = json.load(f)
            groups = {g.get('Name'): g.get('Ids') for g in (d3.get('Groups') or [])}
        except Exception:
            stats['model3 读失败'] += 1
            continue

        src = truth.get(mk) or {}
        src_eye = sorted(src.get('eye') or [])
        src_lip = sorted(src.get('mouth') or [])
        our_eye = sorted(groups.get('EyeBlink') or [])
        our_lip = sorted(groups.get('LipSync') or [])

        moc3 = os.path.join(l2d, mk, mk + '.moc3')
        has_eye_param = False
        try:
            with open(moc3, 'rb') as f:
                b = f.read()
            has_eye_param = (b'ParamEyeLOpen' in b and b'ParamEyeROpen' in b)
        except Exception:
            pass

        if src_eye:
            # 真源有组件 ⇒ 我们的组必须完全等于真源
            stats['真源有组件'] += 1
            if our_eye != src_eye:
                mismatch_eye.append((mk, src_eye, our_eye))
        else:
            # 真源无组件 ⇒ 判断「建组是否有 moc3 参数支撑」
            stats['真源无组件'] += 1
            if our_eye:
                if has_eye_param:
                    stats['真源无组件但moc3有参数→建组合理'] += 1
                else:
                    stats['真源无组件且moc3无参数→不该建组'] += 1
                    mismatch_eye.append((mk, [], our_eye))
            else:
                if has_eye_param:
                    stats['真源无组件,moc3有参数,我们没建组'] += 1
                    both_present_but_ours_missing.append(mk)
                else:
                    stats['真源无组件,无参数,未建组'] += 1

        if src_lip:
            stats['Lip真源有'] += 1
            if our_lip != src_lip:
                mismatch_lip.append((mk, src_lip, our_lip))
        elif our_lip:
            stats['Lip真源无但建了'] += 1

    print('\n统计:')
    for k, v in stats.most_common():
        print(f'  {k:<42}{v:>5}')

    print(f'\n=== 判据结论 ===')
    print(f'  真源有组件的模型里，我们的 Groups 与真源不一致: {len(mismatch_eye)}')
    for mk, s, o in mismatch_eye[:10]:
        print(f'    {mk}: 真源 {s} ≠ 我们 {o}')
    print(f'  LipSync 不一致: {len(mismatch_lip)}')
    for mk, s, o in mismatch_lip[:10]:
        print(f'    {mk}: 真源 {s} ≠ 我们 {o}')
    if both_present_but_ours_missing:
        print(f'\n  ⚠️ moc3 有参数但我们没建组（可能漏了）：{len(both_present_but_ours_missing)}')
        print(f'    {both_present_but_ours_missing[:10]}')

    ok = (not mismatch_eye and not mismatch_lip and not both_present_but_ours_missing)
    print(f'\n  ⇒ {"✅ 全部一致，硬编码恰是真源，P1 无改动必要" if ok else "⚠️ 有差异，需处理"}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
