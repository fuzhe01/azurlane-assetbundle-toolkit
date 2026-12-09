#!/usr/bin/env python3
"""§332b 修正 physics 白名单的判据：参数名在 `Destination.**Id**`，不是 `Target`。

## 事故（本轮，仪器自测抓到的）
```
我第一次用 `Destination.Target` 当参数名 ⇒ 全部是字符串 `"Parameter"`（**类型标识**）
⇒ 与 costume_params 求交集得 **0 个** ⇒ 自测失败（审核说要 2 个）
⇒ 这是「仪器坏了当成事实」的第 N 次 —— **好在这次自测拦住我了**

真实结构（gaoxiong_7 首项）：
  Output[0] = { Destination: { Target: "Parameter", **Id: "Param"** }, Scale: 20.671, ... }
  Input[0]  = { Source: { Target: "Parameter", Id: "ParamEyeROpen" }, ... }
⇒ **参数名 = Destination.Id**
```

## 本版判据
```
参数名 = Destination.Id（Target 只是 "Parameter" 类型串）
自测：必须检出 gaoxiong_7 含 Touch_drag21、qiershazhi_2 含 touch_drag1
      ⇒ 若仍 0 ⇒ 说明 costume_params 与 physics 用的不是同一套命名 ⇒ 要打出来对比
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

_HERE = os.path.dirname(os.path.abspath(__file__))

if _HERE not in sys.path:

    sys.path.insert(0, _HERE)

import paths as P  # noqa: E402

ROOT = P.ROOT
L2D = os.path.join(ROOT, 'Output', 'Live2D')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'physics_overrides.json')
CU = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json')

EXPECT = {'gaoxiong_7': {'Touch_drag21'}, 'qiershazhi_2': {'touch_drag1'}}


def dest_names(phys):
    """从 physics3 dict 抽 Output 的目标参数名（用 Id，不是 Target）。"""
    out = set()
    for sr in (phys.get('PhysicsSettings') or []):
        if not isinstance(sr, dict):
            continue
        for o in (sr.get('Output') or []):
            if not isinstance(o, dict):
                continue
            d = o.get('Destination') or {}
            nm = d.get('Id') or d.get('Target')
            if nm and str(nm) != 'Parameter':
                out.add(str(nm))
    return out


def main():
    cos = json.load(open(CU, encoding='utf-8'))
    cos_ids = {}
    for m, rows in cos.items():
        ids = {str(r['id']) for r in (rows or []) if isinstance(r, dict) and r.get('id')}
        if ids:
            cos_ids[m] = ids
    print(f'costume_params: {len(cos_ids)} 个模型')

    hits = {}
    scanned = 0
    for name in sorted(os.listdir(L2D)):
        pj = os.path.join(L2D, name, f'{name}.physics3.json')
        if not os.path.isfile(pj):
            continue
        scanned += 1
        try:
            d = json.load(open(pj, encoding='utf-8'))
        except Exception:
            continue
        dst = dest_names(d)
        inter = dst & cos_ids.get(name, set())
        if inter:
            hits[name] = sorted(inter)

    print(f'\n扫描 {scanned} 个 physics3.json')
    print(f'physics Output.Id ∩ 玩家可点参数：**{len(hits)} 个模型**')
    for m, ps in sorted(hits.items()):
        print(f'  {m}: {ps}')

    ok = True
    for m, want in EXPECT.items():
        got = set(hits.get(m) or [])
        if not (got & want):
            print(f'  ❌ 自测：期望 {m} 含 {sorted(want)}，实际 {sorted(got)}')
            ok = False
            # 打出来对比，便于判断是否命名口径不同
            pj = os.path.join(L2D, m, f'{m}.physics3.json')
            if os.path.isfile(pj):
                dd = dest_names(json.load(open(pj, encoding='utf-8')))
                print(f'     该模型 physics Output.Id: {sorted(dd)[:12]}')
                print(f'     该模型 costume ids:      {sorted(cos_ids.get(m, set()))[:12]}')
    if ok:
        print('\n  ✅ 仪器自测通过（检出审核给的 2 条）')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'note': 'physics Output 会覆盖的玩家可点参数（非空 ⇒ 需在 beforeModelUpdate 复写一次）',
                   'models': hits}, f, ensure_ascii=False, indent=1)
    print(f'\n已写盘 {OUT}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())