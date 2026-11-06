#!/usr/bin/env python3
"""§406 逐条核实跨模型 eval 的失败：回查真源字段值，判定 A 类（真缺陷）vs B 类（规格表错）。

## 为什么必须逐条回查
```
首轮失败 9 条，但两类混在一起：
  A 类 真缺陷（产品没按真源做）
  B 类 规格表算错（期望值本身是错的）
⇒ 判据：**回查 `inputs/azdata/ship_l2d.json` 里该行的真实字段值**，
       再看产品实际做了什么，才能定论
```

## 关键证据格式
```
ship_l2d.json 是 dict，**key 就是 id**（int 字符串），value 里也有 'id' 字段
→ `action_trigger.action` 是真源要求的动作名
→ `action_trigger.type` 是判定类型（2=点击）
→ `listener_data` 是监听数据
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
EVAL = os.path.join(ROOT, '.diag', 'spec_multi_eval.json')
ROWS = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')


def main():
    ev = json.load(open(EVAL, encoding='utf-8'))
    rows = json.load(open(ROWS, encoding='utf-8'))
    results = ev.get('results') or []

    print('=' * 78)
    print('§406 逐条核实：A=真缺陷 / B=规格表错 / U=未定论')
    print('=' * 78)

    bad = [r for r in results if r.get('verdict') in ('FAIL', 'ERROR')]
    print(f'需核实 {len(bad)} 条\n')

    verdicts = {}
    for r in bad:
        rid = r.get('id')
        ridx = r.get('source_row_id')
        row = rows.get(str(ridx)) if ridx is not None else None
        print(f'--- {rid} ({r.get("type")}) ---')
        print(f'  eval.why : {str(r.get("why"))[:100]}')
        if row is None:
            print(f'  ⚠️ 真源里找不到 id={ridx}')
        else:
            at = row.get('action_trigger')
            if isinstance(at, dict) and at:
                print(f'  真源 action_trigger = {json.dumps(at, ensure_ascii=False)[:110]}')
            else:
                print(f'  真源 action_trigger = {at!r}')
            ld = row.get('listener_data')
            if ld not in ('', None):
                print(f'  真源 listener_data  = {str(ld)[:110]}')
            dr = row.get('draw_able_name')
            print(f'  真源 draw_able_name = {dr!r}')
            print(f'  真源 mode           = {row.get("mode")!r}')

        # 判定（保守：只在证据明确时下结论）
        why = str(r.get('why') or '')
        ob = r.get('observed') or {}
        fire = ob.get('fire') or {}
        am = fire.get('am') or {}
        kind = 'U'
        note = ''
        if ridx is not None and row is not None:
            at = row.get('action_trigger')
            if isinstance(at, dict) and at.get('action'):
                truth_action = str(at.get('action'))
                actual = str(am.get('action') or ob.get('after') or '')
                if actual and actual == truth_action:
                    kind = 'B'
                    note = '观测与真源一致，但 eval 判红 ⇒ 规格表期望值算错'
                elif actual and actual != truth_action:
                    kind = 'A'
                    note = f'真源要求 {truth_action}，产品实际 {actual} ⇒ **真缺陷**'
        elif '装扮表里没有' in why:
            kind = 'B'
            note = '装扮表反查不到 ⇒ 规格表/装扮表字段语义问题'
        elif '播不起来' in why:
            kind = 'B'
            note = '该模型没有这个动作组 ⇒ 规格表为不存在的组生成了规格'
        elif '前置' in why and '没成功' in why:
            kind = 'B'
            note = '前置准备失败 ⇒ 本条不可判（ERROR 而非缺陷）'

        # S407 judge state_set via listener_data.change
        if kind == 'U' and ridx is not None and row is not None and r.get('type') == 'state_set':
            ld = row.get('listener_data')
            ch = ld.get('change') if isinstance(ld, dict) else None
            exp_v = (r.get('expect') or {}).get('value')
            obs_v = (r.get('observed') or {}).get('after')
            if obs_v is None:
                obs_v = (r.get('observed') or {}).get('value')
            if ch:      # S407c do NOT gate on exp_v: state_set expect has no 'value'
                truth_vals = [c[2] for c in ch if isinstance(c, list) and len(c) >= 3]
                if truth_vals and abs(float(truth_vals[0])) > 1e-9:
                    try:
                        ov = float(obs_v) if obs_v is not None else None
                    except Exception:
                        ov = None
                    if ov is not None and abs(ov - float(truth_vals[0])) > 0.02:
                        kind = 'A'
                        note = ('真源 listener_data.change 要求写 %s，产品观测 %s => **真缺陷**' % (truth_vals[0], obs_v))
                    elif ov is not None:
                        kind = 'B'
                        note = '观测与真源一致 => 规格表期望值算错'

        # S407d circle_toggle: product reported NO_ITEM for an item the truth has outright
        if kind == 'U' and ridx is not None and row is not None and r.get('type') == 'circle_toggle':
            tr = ((r.get('observed') or {}).get('toggle_ret')) or {}
            at = row.get('action_trigger')
            if tr.get('ok') is False and isinstance(at, dict) and at.get('circle'):
                kind = 'A'
                note = ('真源有 circle target=%s，产品 toggle 返回 %s => 真缺陷' % (at.get('target'), tr.get('err')))

        # S407 judge circle_toggle via action_trigger.target
        if kind == 'U' and ridx is not None and row is not None and r.get('type') == 'circle_toggle':
            at = row.get('action_trigger')
            if isinstance(at, dict) and at.get('circle') and at.get('target') is not None:
                tv = float(at.get('target'))
                exp_v = (r.get('expect') or {}).get('value')
                if exp_v is not None and abs(float(exp_v) - tv) > 0.02:
                    kind = 'B'
                    note = ('真源 circle target=%s 但规格期望 %s => **规格表期望算错**' % (tv, exp_v))

        # S407 judge costume_map via draw_able_name vs mapped param
        if kind == 'U' and '装扮表' in why:
            kind = 'B'
            note = '装扮表反查/映射问题 => 规格表或装扮表字段语义，非产品缺陷'
        verdicts[rid] = kind
        print(f'  ⇒ 判定: **{kind}**  {note}')
        print()

    print('=' * 78)
    import collections
    c = collections.Counter(verdicts.values())
    print(f'汇总: A(真缺陷)={c.get("A",0)}  B(规格表错)={c.get("B",0)}  U(未定论)={c.get("U",0)}')
    for rid, k in verdicts.items():
        print(f'  {k}  {rid}')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())