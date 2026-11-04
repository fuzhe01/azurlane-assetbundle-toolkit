#!/usr/bin/env python3
"""用官方 py-moc3 读参数值域（零启发式、零浏览器）。

## 权威 section 名（`moc3.SECTION_LAYOUT`）
```
48  parameter.ids              str64
49  parameter.max_values       f32     ← ★ 注意 max 在前
50  parameter.min_values       f32
51  parameter.default_values   f32
52  parameter.repeats          bool
53  parameter.decimal_places   i32
```
⚠️ **`max_values` 的 index(49) 小于 `min_values`(50)** ——
   这正是我前面「排列检验 min<=max」找不到正确对的原因：
   我按 offset 顺序猜，而官方顺序是 max 在前。

## 用法
  py -3 scripts/diag/moc3_param_truth.py                 # 全库汇总
  py -3 scripts/diag/moc3_param_truth.py gaoxiong_7      # 单模型详情（含自验证）
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')

import moc3


def read_params(path):
    """返回 [(name, min, max, default)]"""
    m = moc3.Moc3.from_file(path)
    ids = list(m.get('parameter.ids'))
    mins = list(m.get('parameter.min_values'))
    maxs = list(m.get('parameter.max_values'))
    defs = list(m.get('parameter.default_values'))
    n = min(len(ids), len(mins), len(maxs), len(defs))
    out = []
    for i in range(n):
        out.append((ids[i], float(mins[i]), float(maxs[i]), float(defs[i])))
    return out, m


def main():
    args = sys.argv[1:]

    if args and args[0] != '--all':
        model = args[0]
        p = os.path.join(L2D, model, '%s.moc3' % model)
        print('=' * 88)
        print(f'{model}.moc3 参数值域（py-moc3 官方 section）')
        print('=' * 88)
        params, m = read_params(p)
        print(f'\n  参数数 {len(params)}')
        print(f'  前 6:')
        for nm, lo, hi, df in params[:6]:
            print(f'    {nm:<24} min={lo:>8.3f} max={hi:>8.3f} def={df:>7.3f}')

        print(f'\n【drag/touch 参数】')
        for nm, lo, hi, df in params:
            if 'drag' in nm.lower() or 'touch' in nm.lower():
                print(f'    {nm:<24} min={lo:>8.3f} max={hi:>8.3f} def={df:>7.3f}')

        print(f'\n【自验证：浏览器实测对照】')
        truth = {'Touch_drag21': (0.0, 6.0), 'Touch_drag19': (0.0, 1.0),
                 'Touch_drag20': (0.0, 1.0)}
        dmap = {nm: (lo, hi) for nm, lo, hi, df in params}
        allok = True
        for nm, (tlo, thi) in truth.items():
            if nm in dmap:
                lo, hi = dmap[nm]
                ok = abs(lo - tlo) < 1e-3 and abs(hi - thi) < 1e-3
                print(f'  {nm:<24} 离线=[{lo:.3f},{hi:.3f}]  实测=[{tlo},{thi}]  '
                      + ('✅' if ok else '❌'))
                allok = allok and ok
            else:
                print(f'  {nm:<24} 不在参数表 ❌')
                allok = False
        print()
        print('  ⇒ ' + ('**离线解析可信（3/3 一致）**' if allok else '**不可信**'))
        return 0 if allok else 1

    # 全库：只为 T12 的 6 个模型读值域（省时间）
    d = json.load(open(os.path.join(ROOT, '.diag', 't12_candidates.json'), encoding='utf-8'))
    need = {}
    for rec in d['candidates']:
        mk, pid = rec[0], rec[1]
        need.setdefault(mk, []).append(pid)

    print('=' * 96)
    print(f'T12 需要的值域（{len(need)} 模型，离线）')
    print('=' * 96)

    out = {}
    for mk, pids in need.items():
        p = os.path.join(L2D, mk, '%s.moc3' % mk)
        if not os.path.isfile(p):
            print(f'  {mk}: moc3 不存在')
            continue
        try:
            params, m = read_params(p)
        except Exception as e:
            print(f'  {mk}: 解析失败 {e}')
            continue
        dmap = {nm: (lo, hi) for nm, lo, hi, df in params}
        out[mk] = {}
        print(f'\n  {mk}  ({len(params)} 参数)')
        for pid in pids:
            if pid in dmap:
                lo, hi = dmap[pid]
                out[mk][pid] = [lo, hi]
                print(f'    {pid:<22} min={lo:>8.3f} max={hi:>8.3f}')
            else:
                out[mk][pid] = None
                print(f'    {pid:<22} ❌ 不在参数表（该模型的参数名不同）')

    dst = os.path.join(ROOT, '.diag', 'param_range_cache.json')
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n  已写缓存: {dst}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
