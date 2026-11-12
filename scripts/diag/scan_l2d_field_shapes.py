#!/usr/bin/env python3
"""【L2D 互动机制总账 · 第 1 步】逐字段扫全库「形态」。

## 要回答的问题
「L2D 互动还会有其它吗？」——不能靠 type 清单回答，因为风险在**同一字段的多种形态**。
本脚本对配置里出现的**每一个字段**做形态统计，输出：
  · 该字段在多少行出现
  · 值的类型分布（number / string / array / object / null）
  · 若是对象，其**键集**有哪些不同形态
  · 若是数组，元素结构有几种
  · 若是字符串，是否符合某种可识别模式（区名 / 动作名 / 参数名）
⇒ 输出 `docs/spec/l2d_field_shapes.json` + 控制台摘要

## 判据（形态是否\"可疑\"）
```
① 同一字段出现 ≥2 种值类型            ⇒ 可疑（实现方容易只处理一种）
② 对象字段的键集有 ≥2 种形态          ⇒ 可疑（state_sets 就是这种）
③ 数组字段的元素长度/类型不一致        ⇒ 可疑
④ 字符串字段既有\"动作组名\"又有\"区名\"   ⇒ 可疑（语义分叉）
```
## 用法
    py -3 scripts/diag/scan_l2d_field_shapes.py
    py -3 scripts/diag/scan_l2d_field_shapes.py --json   # 只输出摘要
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import paths as P  # noqa: E402

CFG = os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json')
L2D_ROOT = os.path.join(P.OUT, 'Live2D')
DST = os.path.join(ROOT, 'docs', 'spec', 'l2d_field_shapes.json')


def vtype(v):
    if v is None:
        return 'null'
    if isinstance(v, bool):
        return 'bool'
    if isinstance(v, (int, float)):
        return 'number'
    if isinstance(v, str):
        return 'string'
    if isinstance(v, list):
        return 'array'
    if isinstance(v, dict):
        return 'object'
    return type(v).__name__


def str_shape(s):
    """给字符串分类：区名 / 动作名 / 参数名 / 其它。"""
    low = s.lower()
    if re.match(r'^touch(drag|idle|head|body|special)\d*$', low):
        return 'area-name'
    if re.match(r'^touch_(drag|idle)\d+$', low):
        return 'action-name'
    if re.match(r'^(idle|main|login|home|mission|complete|effect|wedding)\d*$', low):
        return 'action-name'
    if re.match(r'^param', low) or re.match(r'^[A-Z][A-Za-z0-9_]*$', s):
        return 'param-name'
    return 'other'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    cfg = json.load(open(CFG, encoding='utf-8'))

    # 每个字段的形态账本
    field_rows = Counter()
    field_vtypes = defaultdict(Counter)      # 字段 -> 值类型计数
    field_objkeys = defaultdict(Counter)     # 对象字段 -> 键集签名计数
    field_arrlen = defaultdict(Counter)      # 数组字段 -> 元素个数计数
    field_arrtypes = defaultdict(Counter)    # 数组字段 -> 元素类型计数
    field_strshape = defaultdict(Counter)    # 字符串字段 -> 形态分类
    field_samples = defaultdict(list)        # 每字段 1-2 个样例

    # 预载每个模型的动作组集合（判断字符串是"动作名"还是"区名"）
    model_groups = {}
    model_drawables = {}
    for m in os.listdir(L2D_ROOT):
        d = os.path.join(L2D_ROOT, m, 'motion')
        if os.path.isdir(d):
            model_groups[m] = set(
                f[:-len('.motion3.json')] for f in os.listdir(d) if f.endswith('.motion3.json'))

    models = 0
    rows_total = 0
    for m, rows in cfg.items():
        if not isinstance(rows, list):
            continue
        models += 1
        for r in rows:
            if not isinstance(r, dict):
                continue
            rows_total += 1
            for k, v in r.items():
                field_rows[k] += 1
                t = vtype(v)
                field_vtypes[k][t] += 1
                if t == 'object':
                    field_objkeys[k]['|'.join(sorted(v.keys()))] += 1
                    if len(field_samples[k]) < 2:
                        field_samples[k].append({m: v})
                elif t == 'array':
                    field_arrlen[k][len(v)] += 1
                    for e in v[:3]:
                        field_arrtypes[k][vtype(e)] += 1
                    if len(field_samples[k]) < 2:
                        field_samples[k].append({m: v})
                elif t == 'string':
                    field_strshape[k][str_shape(v)] += 1
                    if len(field_samples[k]) < 2:
                        field_samples[k].append({m: v})
                else:
                    if len(field_samples[k]) < 2:
                        field_samples[k].append({m: v})

    # 可疑度评分
    report = {}
    suspicious = []
    for k in sorted(field_rows, key=lambda x: -field_rows[x]):
        vt = dict(field_vtypes[k])
        ok = dict(field_objkeys[k])
        al = dict(field_arrlen[k])
        at = dict(field_arrtypes[k])
        ss = dict(field_strshape[k])
        flags = []
        if len([t for t in vt if vt[t] > 0]) >= 2:
            flags.append('多值类型:%s' % '/'.join(vt.keys()))
        if len(ok) >= 2:
            flags.append('键集有%d种形态' % len(ok))
        if len(at) >= 2:
            flags.append('数组元素类型不一致:%s' % '/'.join(at.keys()))
        if 'string' in vt:
            named = [x for x in ss if x in ('area-name', 'action-name')]
            if len(named) >= 2:
                flags.append('字符串语义分叉:%s' % '/'.join(named))
        report[k] = {
            'rows': field_rows[k],
            'valueTypes': vt,
            'objKeyShapes': ok,
            'arrayLens': al,
            'arrayElemTypes': at,
            'strShapes': ss,
            'suspicious': flags,
            'samples': field_samples[k],
        }
        if flags:
            suspicious.append((k, field_rows[k], flags))

    out = {
        'generated': '2026-11-13',
        'models': models,
        'rows': rows_total,
        'fields': report,
        'suspicious': [{'field': k, 'rows': n, 'flags': f} for k, n, f in suspicious],
    }
    os.makedirs(os.path.dirname(DST), exist_ok=True)
    json.dump(out, open(DST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    if a.json:
        print(json.dumps({'models': models, 'rows': rows_total,
                          'fields': len(report),
                          'suspicious': out['suspicious']}, ensure_ascii=False, indent=1))
        return 0

    print('=== L2D 字段形态总账 ===')
    print('模型 %d / 行 %d / 字段 %d' % (models, rows_total, len(report)))
    print()
    print('=== ⚠️ 可疑字段（多形态，实现方容易只处理一种）%d 个 ===' % len(suspicious))
    for k, n, f in suspicious:
        print('  %-22s %-6d 行  %s' % (k, n, '; '.join(f)))
        r = report[k]
        if r['objKeyShapes']:
            for sig, c in list(r['objKeyShapes'].items())[:3]:
                print('      键集(%dx): %s' % (c, sig[:100]))
        if r['strShapes']:
            print('      字符串形态:', r['strShapes'])
        if r['arrayElemTypes']:
            print('      数组元素类型:', r['arrayElemTypes'], ' 长度:', r['arrayLens'])
    print()
    print('=== 全部字段形态（按行数）===')
    for k in sorted(report, key=lambda x: -report[x]['rows']):
        r = report[k]
        mark = '⚠️ ' if r['suspicious'] else '   '
        print('  %s%-22s %-6d %s' % (mark, k, r['rows'], list(r['valueTypes'].keys())))
    print()
    print('→ 已写入', DST)
    return 0


if __name__ == '__main__':
    sys.exit(main())