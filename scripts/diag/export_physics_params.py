#!/usr/bin/env python3
"""导出 physics3 驱动的参数名单（D3c「不跳」判据要排除它们，审核第十二轮 P2-2）。

## 为什么需要
```
D3c 判据：相邻帧同参数差 < 幅度 20% 的比例 > 99%
但物理驱动的参数（头发/裙子/胸）本来就会"跳"（阻尼振荡的极值）
⇒ 不排除它们，99% 分母会混进物理参数 ⇒ 假 FAIL
```

## physics3.json 结构（Cubism 3/4/5）
```json
{ "PhysicsSettings": [
    { "Input":  [ {"Source": {"Target": "ParamAngleX"}} ],
      "Output": [ {"Destination": {"Target": "ParamHairFront"}} ] } ] }
```
⇒ 所有 Input.Source.Target 与 Output.Destination.Target 都算"被物理涉及"

用法：
  py -3 scripts/diag/export_physics_params.py
  py -3 scripts/diag/export_physics_params.py --out Output/gallery_v2/physics_params.json
"""
import argparse
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

L2D = os.path.join(_ROOT, 'Output', 'Live2D')


def params_of(phys):
    """从一个 physics3 dict 里取 {输入集合, 输出集合}。

    ⚠️ 字段是 `Source.Id` / `Destination.Id`，**不是 `.Target`**
       —— `Target` 恒为字符串 "Parameter"（Cubism 的类型标签）。
       2026-11-10 实测 ougen_8.physics3.json：
         Input[0]  = {"Source": {"Target": "Parameter", "Id": "ParamAngleX"}, ...}
         Output[0] = {"Destination": {"Target": "Parameter", "Id": "Param57"}, ...}
       第一版读 `.Target` ⇒ 全库并集只有 1 个值 'Parameter'（一眼假）。
    """
    ins, outs = set(), set()
    for st in (phys.get('PhysicsSettings') or []):
        for x in (st.get('Input') or []):
            src = x.get('Source') or {}
            t = src.get('Id') or src.get('TargetName')
            if isinstance(t, str) and t and t != 'Parameter':
                ins.add(t)
        for x in (st.get('Output') or []):
            dst = x.get('Destination') or {}
            t = dst.get('Id') or dst.get('TargetName')
            if isinstance(t, str) and t and t != 'Parameter':
                outs.add(t)
    return ins, outs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='Output/gallery_v2/physics_params.json')
    a = ap.parse_args()

    by_model = {}
    n_phys = 0
    n_models = 0
    for m in sorted(os.listdir(L2D)):
        d = os.path.join(L2D, m)
        if not os.path.isdir(d):
            continue
        n_models += 1
        allp = set()
        for f in os.listdir(d):
            if not f.endswith('.physics3.json'):
                continue
            n_phys += 1
            try:
                phys = json.load(open(os.path.join(d, f), encoding='utf-8'))
            except Exception:  # noqa: BLE001
                continue
            ins, outs = params_of(phys)
            allp |= ins
            allp |= outs
        if allp:
            by_model[m] = sorted(allp)

    out = {'models': len(by_model), 'models_total': n_models,
           'physics_files': n_phys,
           'note': 'physics3 的 Input.Source.Target ∪ Output.Destination.Target'
                   '（阻尼振荡会天然产生跳变，D3c 必须排除）',
           'by_model': by_model}
    p = os.path.join(_ROOT, a.out)
    json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('物理文件 %d 个 / 模型 %d 个（其中 %d 个有物理参数）'
          % (n_phys, n_models, len(by_model)))
    allp = set()
    for v in by_model.values():
        allp |= set(v)
    print('参数并集 %d 个；样例：%s' % (len(allp), sorted(allp)[:8]))
    print('落盘:', a.out)
    # 3 个样例，供肉眼核对
    for m in sorted(by_model)[:3]:
        print('  %-20s %d 个：%s' % (m, len(by_model[m]), by_model[m][:6]))
    return 0


if __name__ == '__main__':
    sys.exit(main())