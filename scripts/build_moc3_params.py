#!/usr/bin/env python3
"""§352 生成**全库 moc3 参数表缓存** —— 第 2 道闸的数据源。

## 为什么需要它（审核的关键判据）
```
第 1 道闸「动作组名 ∈ 本模型 motion 目录」**不够**：
  多个模型共享同样的组名（`touch_idle11` / `touch_idle24` / `touch_drag3` 到处都有）
  ⇒ 别的模型的行照样命中 ⇒ 实测 ougen_8 混入 `zppaxz3`（属于 skin_id=107102）

第 2 道闸「参数名 ∈ 本模型 moc3 参数表」才是**唯一能证明归属**的判据。
```

## 数据源：官方 py-moc3（已验证可用）
```
import moc3  →  0.1.0
section 48  `parameter.ids`  str64     ← 参数名清单
section 49  `parameter.max_values`  f32
section 50  `parameter.min_values`  f32
section 51  `parameter.default_values`
⚠️ 只需要 48（名字清单）用来做归属判定，不需要值域
```

## 产物
```
Output/gallery_v2/moc3_params.json
  { model: ["ParamAngleX", "Param1", ...] }
自测：ougen_8 必须含 ButtHeart1 / KissShow（审核实测过这两个在它 moc3 里）
     lafeiii_3 必须 **不含** zppaxz3（那个属于 skin_id=107102）
```

## 用法
```
py -3 scripts/build_moc3_params.py            # 全库
py -3 scripts/build_moc3_params.py --models ougen_8
```
"""
import argparse
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from paths import LIVE2D_OUT, GALLERY_OUT  # noqa: E402

OUT = os.path.join(GALLERY_OUT, 'moc3_params.json')


def read_ids(moc_path):
    """读 moc3 的 parameter.ids（section 48）→ 参数名列表。

    ⚠️ API 是 `moc3.Moc3.**from_file**(path)`，不是 `Moc3(path)`
       （第一版报 `__init__() takes 1 positional argument but 2 were given`）
    ⚠️ `parameter_ids` 是**属性**，不是方法（第二版报 `'list' object is not callable`）
       ⇒ 直接 `m.parameter_ids`，不加括号
    ⇒ 两次都被自测拦住（0 参数）
    """
    import moc3
    m = moc3.Moc3.from_file(moc_path)
    ids = getattr(m, 'parameter_ids', None)
    if isinstance(ids, list):
        return [str(x) for x in ids]
    if callable(ids):
        try:
            v = ids()
            if v:
                return [str(x) for x in v]
        except Exception:
            pass
    # 回退：section 48 的 str64 定长
    try:
        raw = m.get(48)
    except Exception:
        raw = None
    if raw and isinstance(raw, (bytes, bytearray)):
        out = []
        for i in range(0, len(raw), 64):
            chunk = raw[i:i + 64]
            z = chunk.split(b'\x00', 1)[0]
            if z:
                try:
                    out.append(z.decode('utf-8'))
                except Exception:
                    pass
        return out
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', nargs='*', default=None)
    a = ap.parse_args()

    models = a.models or sorted(d for d in os.listdir(LIVE2D_OUT)
                                if os.path.isdir(os.path.join(LIVE2D_OUT, d)))
    out = {}
    fails = []
    for m in models:
        p = os.path.join(LIVE2D_OUT, m, f'{m}.moc3')
        if not os.path.isfile(p):
            # 大小写不敏感兜底：找目录下唯一的 .moc3
            d = os.path.join(LIVE2D_OUT, m)
            cands = [f for f in os.listdir(d) if f.lower().endswith('.moc3')]
            if len(cands) == 1:
                p = os.path.join(d, cands[0])
            else:
                fails.append((m, 'no-moc3'))
                continue
        try:
            ids = read_ids(p)
        except Exception as e:
            fails.append((m, f'read-err:{str(e)[:60]}'))
            continue
        if not ids:
            fails.append((m, 'empty-ids'))
            continue
        out[m] = ids

    os.makedirs(GALLERY_OUT, exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)

    print(f'扫描 {len(models)} 模型，成功 {len(out)}，失败 {len(fails)}')
    if fails:
        for m, why in fails[:8]:
            print(f'  ✗ {m}: {why}')
    print(f'已写 {OUT}')

    # ── 自测（审核给的两个已知答案）──
    print('\n=== 自测 ===')
    ok = True
    o = set(out.get('ougen_8') or [])
    for p in ('ButtHeart1', 'KissShow'):
        good = p in o
        print(f'  {"✅" if good else "❌"} ougen_8 必须含 {p}（实际 moc3 参数数 {len(o)}）')
        ok = ok and good
    l = set(out.get('lafeiii_3') or [])
    bad = 'zppaxz3'
    good = bad not in l
    print(f'  {"✅" if good else "❌"} lafeiii_3 必须**不含** {bad}（它属于 skin_id=107102）')
    ok = ok and good
    if l:
        print(f'     lafeiii_3 moc3 参数数 {len(l)}')
    print('\n' + ('✅ 仪器自测通过' if ok else '❌ 仪器自测失败 —— 结论作废'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())