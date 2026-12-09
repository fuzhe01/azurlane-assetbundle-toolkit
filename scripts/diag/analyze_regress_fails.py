#!/usr/bin/env python3
"""analyze_regress_fails.py — 分析回归 FAIL 的成因分类。

## 为什么要分类
15 个 FAIL 可能来自三种完全不同的原因，修法相反：
```
A. 生成器 bug（真源多行被覆盖）      → 修生成器
B. 页面 bug（点击没生效）            → 修页面
C. 期望值错（真源 target 与实际语义不符）→ 修期望值判据
```
不分类就逐个"修"，会重蹈「逐个 Live2D 逐个问题修」的覆辙。

## 判据
对每个 FAIL：
  ① 读 l2d_behavior 的期望（onValue / param）
  ② 读真源对应行（确认期望是否来自正确的行）
  ③ 检查同 draw 是否有多行（A 类）
  ④ 检查页面实际值（B/C 类：v0=v1 说明点击无效，v1≠0 说明语义错）

## 用法
py -3 scripts/diag/analyze_regress_fails.py
"""
import io
import json
import os
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

R = r'D:\azurlane-assetbundle-toolkit'
DIAG = os.path.join(R, '.diag')
BEH = os.path.join(R, 'Output', 'gallery_v2', 'l2d_behavior')
SRC = os.path.join(R, 'inputs', 'azdata', 'ship_l2d.json')
TPL = os.path.join(R, 'inputs', 'azdata', 'ship_skin_template.json')
OUT = os.path.join(R, 'docs', 'REGRESS_FAIL_ANALYSIS.md')


def load(p):
    return json.load(io.open(p, encoding='utf-8'))


def main():
    tpl = load(TPL)
    src = load(SRC)
    rows = src if isinstance(src, list) else list(src.values())

    # 收集所有回归结果
    fails = defaultdict(list)
    for f in sorted(os.listdir(DIAG)):
        if not (f.startswith('l2d_regress_') and f.endswith('.json')):
            continue
        try:
            r = load(os.path.join(DIAG, f))
        except Exception:
            continue
        if not r.get('fail'):
            continue
        m = r.get('model')
        for it in r.get('results') or []:
            if it.get('verdict') == 'FAIL':
                fails[m].append(it)

    if not fails:
        print('没有 FAIL')
        return

    lines = []
    A = lines.append
    A('# Live2D 回归 FAIL 成因分析')
    A('')
    A('> 由 `scripts/diag/analyze_regress_fails.py` 自动生成。')
    A('> 基线：PASS 103 / FAIL 15 / SKIP 378（136 个画廊模型）')
    A('')
    A('## 为什么必须先分类再修')
    A('')
    A('15 个 FAIL 来自三种完全不同的原因，修法相反：')
    A('')
    A('| 类别 | 特征 | 修法 |')
    A('|---|---|---|')
    A('| **A. 生成器 bug** | 真源同 draw 多行，生成器只保留最后一行 | 修 `build_l2d_behavior.py` 聚合并发 |')
    A('| **B. 页面写不进** | `v0==v1==0`（点击完全无效） | 查 `_initOvHold` / `stateApply` 优先级 |')
    A('| **C. 期望值语义错** | `v1` 有值但 ≠ `exp` | 修判据（真源 target 与实际写入语义不符） |')
    A('')
    A('**不分类就逐个修 = 重蹈「逐个 Live2D 逐个问题修」的覆辙。**')
    A('')

    cat_a, cat_b, cat_c = [], [], []
    for model, items in sorted(fails.items()):
        sids = {int(k) for k, v in tpl.items()
                if isinstance(v, dict) and str(v.get('painting') or '') == model}
        beh = {}
        bp = os.path.join(BEH, model + '.json')
        if os.path.isfile(bp):
            beh = load(bp)
        for it in items:
            draw = it.get('draw')
            param = it.get('param')
            v0, v1, exp = it.get('v0'), it.get('v1'), it.get('exp')
            # 真源：该 (skin, draw) 有几行
            src_rows = [r for r in rows if isinstance(r, dict)
                        and r.get('ship_skin_id') in sids
                        and str(r.get('draw_able_name') or '') == draw]
            # 该 draw 的 behavior 有几条 state_toggle
            zz = (beh.get('zones') or {}).get(draw) or {}
            toggles = [e for e in (zz.get('effects') or [])
                       if e.get('kind') == 'state_toggle']
            src_params = [str(r.get('parameter') or '') for r in src_rows]
            rec = {
                'model': model, 'draw': draw, 'param': param,
                'v0': v0, 'v1': v1, 'exp': exp,
                'srcRowCount': len(src_rows),
                'srcParams': src_params,
                'behToggles': [(e.get('param'), e.get('onValue')) for e in toggles],
                'srcIds': (zz.get('source') or {}).get('ids'),
            }
            # 分类
            if len(src_rows) > 1 and len(toggles) < len(src_rows):
                cat_a.append(rec)
            elif v0 == v1 == 0:
                cat_b.append(rec)
            else:
                cat_c.append(rec)

    for title, arr, desc in (
        ('A. 生成器 bug：真源同 draw 多行未聚合', cat_a,
         '真源同一 (skin, draw) 有多行，生成器只保留了最后一行 ⇒ 丢了前面的 param。'),
        ('B. 页面写不进：点击完全无效', cat_b,
         '`v0==v1==0`：点击后参数没变。可能是 `_initOvHold` 优先级覆盖，或该区的 `_on` 未建立。'),
        ('C. 期望值语义错：有值但不等', cat_c,
         '`v1≠0` 但 `≠exp`：点击生效了，但真源 target 与实际写入语义不符（如 offValue 不是 range[0]）。'),
    ):
        A('## %s（%d 条）' % (title, len(arr)))
        A('')
        A(desc)
        A('')
        if arr:
            A('| 模型 | draw | param | v0→v1 | exp | 真源行数 | 真源 param | behavior toggles |')
            A('|---|---|---|---|---|---|---|---|')
            for r in arr:
                A('| `%s` | `%s` | `%s` | %s→%s | %s | %d | %s | %s |'
                  % (r['model'], r['draw'], r['param'], r['v0'], r['v1'], r['exp'],
                     r['srcRowCount'],
                     ', '.join('`%s`' % p for p in r['srcParams']),
                     ', '.join('%s=%s' % (p, v) for p, v in r['behToggles']) or '无'))
        A('')

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('已生成: %s' % OUT)
    print()
    print('A 生成器 bug: %d 条' % len(cat_a))
    print('B 页面写不进: %d 条' % len(cat_b))
    print('C 期望值语义错: %d 条' % len(cat_c))
    print()
    for nm, arr in (('A', cat_a), ('B', cat_b), ('C', cat_c)):
        if not arr:
            continue
        print('--- %s ---' % nm)
        for r in arr[:12]:
            print('  %-22s %-14s param=%-14s v0=%s v1=%s exp=%s srcRows=%d'
                  % (r['model'], r['draw'], r['param'], r['v0'], r['v1'],
                     r['exp'], r['srcRowCount']))


if __name__ == '__main__':
    main()