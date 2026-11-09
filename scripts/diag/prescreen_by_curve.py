#!/usr/bin/env python3
"""S851 离线预判：按「曲线性质」分流后，80 条里还有几条**真正可判**。

## 审核（报告 1）的判定
```
S815 的「播放期间取偏离基线最大的峰值」判据**必然采到曲线首值/峰值**
⇒ 若该参数在触发组自己的曲线里且 nature=='anim'
   ⇒ 观测值无论对错，都**不能归因于 pin**
⇒ 这类条目应标 NO_DISCRIMINATION（不计入 PASS/FAIL），而不是判 PASS 或 FAIL
```

## 零浏览器成本（审核建议 2）
```
数据全在离线表里：
  Output/gallery_v2/motion_curve_sets.json   {模型: {动作组: [参数名...]}}
  Output/gallery_v2/curve_nature.json        {模型: {动作组: {参数名: 'anim'|'const'|'none'}}}
⇒ 直接对 80 条 spec 分流，不启 Chrome
```

## 分流规则
```
该参数不在触发组曲线里                     ⇒ **可判**（观测只能来自 pin）
该参数在曲线里但 nature=='const'           ⇒ **可判**（曲线是定值，不贡献变化）
该参数在曲线里且 nature=='anim'            ⇒ NO_DISCRIMINATION（曲线自己就能产出观测值）
曲线表缺失（模型/组不存在）                ⇒ UNKNOWN（保守：不计入）
```

## 判据
```
输出三类计数：可判 / 无区分力 / 未知
并列出「可判」的具体条目 —— 那才是能拿来算通过率的分母
```

用法：py -3 scripts/diag/prescreen_by_curve.py [spec.json]
"""
import json
import os
import sys
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

CURVES = os.path.join(_ROOT, 'Output', 'gallery_v2', 'motion_curve_sets.json')
NATURE = os.path.join(_ROOT, 'Output', 'gallery_v2', 'curve_nature.json')
# ⚠️ 两张表结构不同（S851 实测）：
#   motion_curve_sets.json  {模型: {动作组: [参数名...]}}
#   curve_nature.json       {note: ..., models: {模型: {动作组: {参数名: 'anim'|'const'}}}}
#   ⇒ nature 要取 d['models']，不是顶层。


def load(p):
    if not os.path.isfile(p):
        return None
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None


def main():
    spec_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        _ROOT, '.diag', 'spec_was_ku80.json')
    doc = json.load(open(spec_path, encoding='utf-8'))
    specs = doc['specs']
    print('spec: %s (%d 条)' % (os.path.basename(spec_path), len(specs)))

    curves = load(CURVES)
    _nat_raw = load(NATURE)
    nature = (_nat_raw or {}).get('models')      # ★ 只在 models 子键下
    print('曲线集: %s' % ('有' if curves else '缺'))
    print('曲线性质: %s' % ('有 (%d 模型)' % len(nature) if nature else '缺'))
    if curves is None or nature is None:
        print('✗ 表格缺失，无法分流')
        return 3

    rows = []
    for s in specs:
        if s.get('type') != 'state_set':
            continue
        i = s.get('input') or {}
        e = s.get('expect') or {}
        model = str(s.get('model') or '')
        trig = str(i.get('trigger_group') or '')
        pid = str(i.get('param') or e.get('param') or '')
        cset = set((curves.get(model) or {}).get(trig) or [])
        in_curve = pid in cset
        nat = None
        if nature:
            nat = ((nature.get(model) or {}).get(trig) or {}).get(pid)
        if not in_curve:
            verdict = 'JUDGEABLE'
            why = '参数不在触发组曲线里 ⇒ 观测只能来自 pin'
        elif nat == 'const':
            verdict = 'JUDGEABLE'
            why = '曲线是定值 ⇒ 不贡献变化'
        elif nat == 'anim':
            verdict = 'NO_DISCRIMINATION'
            why = '曲线是动画 ⇒ 观测值可以是曲线自己产出的'
        elif not nature:
            verdict = 'UNKNOWN'
            why = '缺曲线性质表 ⇒ 保守不计入'
        else:
            verdict = 'NO_DISCRIMINATION'
            why = '曲线驱动该参数，性质未知(%r) ⇒ 保守不计入' % nat
        rows.append(dict(uid=s.get('uid') or '%s@%s' % (s.get('id'), model),
                         id=s.get('id'), model=model, trig=trig, param=pid,
                         in_curve=in_curve, nature=nat, verdict=verdict, why=why))

    c = Counter(r['verdict'] for r in rows)
    print('\n' + '=' * 84)
    print('分流结果（state_set 共 %d 条）' % len(rows))
    print('=' * 84)
    for k in ['JUDGEABLE', 'NO_DISCRIMINATION', 'UNKNOWN']:
        print('  %-22s %3d  (%.1f%%)' % (k, c.get(k, 0), 100.0 * c.get(k, 0) / max(len(rows), 1)))

    print('\n【可判】条目（这才是能算通过率的分子/分母）')
    for r in rows:
        if r['verdict'] == 'JUDGEABLE':
            print('  %-34s trig=%-14s param=%-14s %s'
                  % (r['uid'][:34], r['trig'], r['param'], r['why'][:34]))

    print('\n【无区分力】条目')
    for r in rows:
        if r['verdict'] == 'NO_DISCRIMINATION':
            print('  %-34s trig=%-14s param=%-14s nature=%s'
                  % (r['uid'][:34], r['trig'], r['param'], r['nature']))

    out = os.path.join(_ROOT, '.diag', 'prescreen_curve.json')
    json.dump({'source': spec_path, 'counts': dict(c), 'rows': rows},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n落盘: %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
