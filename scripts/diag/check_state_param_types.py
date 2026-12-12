#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_state_param_types.py — 把「跨动作状态参数候选」对照真源行 type 白名单

## 背景
`audit_state_param_persist.py` 静态扫出「交互动作写非 0、但会被 100+ 个动作清零」的参数
（feiteliekaer_4 有 43 个）。但**不是所有都真的需要跨动作保留**——
判据在 SIREN 的 `writesParam()`（machine.js:135-149）：

```js
writesParam() {
  if (this.offsetX || this.offsetY) return true;
  const t = this.actionTrigger?.type;
  return t===2 || t===5 || t===7 || t===8 || t===10 || t===13 || t===14 || t===15;
}
```
真源依据：`live2ddrag.lua:631-659` 的 `updateParameterUpdateFlag`。
不在白名单的 type（3/4/6/9/11/12）只是**内部记账**，写模型反而会把内部值漏到画面上。

## 本脚本做什么
对每个候选参数：
1. 找到写它的那些行（在 `ship_l2d.json` 里按 `parameter == 参数名` 匹配）
2. 读该行的 `action_trigger.type`
3. 判定：type ∈ 白名单 ⇒ **真需要状态位**；否则 ⇒ 只是内部记账

## 输出
```
真需要状态位（type 在白名单）：N 个
只是内部记账（type 不在白名单）：M 个
```

## 用法
```
py -3 scripts/diag/check_state_param_types.py --model feiteliekaer_4
py -3 scripts/diag/check_state_param_types.py            # 全库
```
"""
import json
import os
import sys

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# SIREN machine.js:135-149 的白名单（真源 live2ddrag.lua:631-659）
WRITES_PARAM_TYPES = {2, 5, 7, 8, 10, 13, 14, 15}
# 不在白名单的：其余全部（走真源 `else` 分支 ⇒ flag=false）
# 🔴 2026-12-13 逐字核对 live2ddrag.lua:631-664 的完整 if/elseif 链：
#   type==2/5/8/7/10/13/14/15 → true（5 还有条件判定）
#   其余（含 1=DRAG_TIME_ACTION、3=DRAG_DOWN_ACTION、4=DRAG_RELATION_XY、
#         6=DRAG_CLICK_MANY、9=DRAG_CLICK_PARAMETER、11=DRAG_CLICK_RANGE、
#         12=DRAG_EXTEND_ACTION_RULE、16=DRAG_GAME_XIAQI_RESULT）
#   → 走 `else slot0._parameterUpdateFlag = false`
# ⇒ 都**不需要**状态位。
#   ⚠️ SIREN 的注释只点名了 3/4/6/9/11/12，实际真源 else 覆盖更多（含 1）。
INTERNAL_ONLY_TYPES = {1, 3, 4, 6, 9, 11, 12, 16}

# 🔴 SDK 标准身体分区（真源 live2d.lua:248/486-487/710 `assistantTouchParts`）：
#    TouchHead / TouchBody / TouchSpecial 是 **C# 侧的 SetTouchParts 分区**，
#    不是 live2ddrag 行 ⇒ **没有 action_trigger.type** ⇒ 不参与
#    updateParameterUpdateFlag 的类型判定 ⇒ 判「不适用」，不是「无法判定」。
SDK_TOUCH_PARTS = {'touch_head', 'touch_body', 'touch_special', 'touch_special_ex'}
# touch_special_ex：assistantinfo.lua:247 的 action2Id（=311），同属 SDK 分区变体。


def load(p):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None


def main():
    argv = sys.argv[1:]
    only = None
    if '--model' in argv:
        only = argv[argv.index('--model') + 1]

    audit = load(os.path.join(R, '.diag', 'state_persist_audit.json'))
    if not audit:
        print('先跑: py -3 scripts/diag/audit_state_param_persist.py --json .diag/state_persist_audit.json')
        return 1
    models = audit.get('models') or {}

    # 权威源：**动作名 → 行**（不是参数名 → 行）
    # 🔴 2026-12-13 修（第一版匹配方式错）：
    #    ship_l2d.json 的 `parameter` 字段存的是**动作名**（如 'touch_drag6'）或 'empty'，
    #    不是参数名（Param162）。符纸行就是 parameter='empty' + action_trigger.action='touch_drag6'。
    #    ⇒ 正确路径：参数名 → 写它的动作（来自 motion3）→ 该动作的行 → 行的 action_trigger.type
    src = load(os.path.join(R, 'inputs', 'azdata', 'ship_l2d.json'))
    rows = src if isinstance(src, list) else list(src.values())
    by_action = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        at = r.get('action_trigger') or {}
        act = at.get('action')
        if not act:
            continue
        # action 可能是数组
        acts = act if isinstance(act, list) else [act]
        for a in acts:
            if not isinstance(a, str):
                continue
            by_action.setdefault(a, []).append({
                'id': r.get('id'),
                'skin': r.get('ship_skin_id'),
                'draw': r.get('draw_able_name'),
                'type': at.get('type'),
                'param': r.get('parameter'),
            })

    targets = [only] if only else sorted(models)
    tot_need = 0
    tot_internal = 0
    tot_unknown = 0
    detail = {}

    for m in targets:
        risky = models.get(m) or {}
        if not risky:
            continue
        need, internal, unknown = [], [], []
        for pid, rec in sorted(risky.items()):
            # 该参数的 writers 是**动作名** ⇒ 用动作名查行
            rs = []
            # 若该参数的 writers **全部**是 SDK 标准分区 ⇒ 不适用（无 action_trigger.type）
            non_sdk = [w for w in rec['writers'] if w not in SDK_TOUCH_PARTS]
            for w in rec['writers']:
                rs.extend(by_action.get(w) or [])
            if not rs:
                if not non_sdk:
                    # 只被 SDK 标准分区写 ⇒ 无 action_trigger.type ⇒ 不适用
                    internal.append((pid, ['sdk'], rec['writers']))
                else:
                    unknown.append((pid, 'writers 无对应行: %s' % ','.join(rec['writers'])[:30]))
                continue
            types = {x['type'] for x in rs if x['type'] is not None}
            hit = types & WRITES_PARAM_TYPES
            if hit:
                need.append((pid, sorted(hit), rec['writers']))
            elif not types:
                # 🔴 2026-12-13：types 为空有两种情况，都归「不适用」：
                #   ① 只被 SDK 标准分区写（touch_head/body/special，无 action_trigger.type）
                #   ② 命中的行 action_trigger.type 是 None
                internal.append((pid, ['no-type'], rec['writers']))
            elif types <= INTERNAL_ONLY_TYPES:
                internal.append((pid, sorted(types), rec['writers']))
            else:
                unknown.append((pid, 'types=%s' % sorted(types)))
        detail[m] = {'need': need, 'internal': internal, 'unknown': unknown}
        tot_need += len(need)
        tot_internal += len(internal)
        tot_unknown += len(unknown)

    print('=== 汇总（对照 SIREN writesParam 白名单 %s）===' % sorted(WRITES_PARAM_TYPES))
    print('  真需要状态位（type 在白名单）:', tot_need)
    print('  不适用（SDK 标准分区写 / type 不在白名单）:', tot_internal)
    print('  无法判定:', tot_unknown)
    print()

    if only:
        d = detail.get(only) or {}
        print('=== %s · 真需要状态位（%d）===' % (only, len(d.get('need') or [])))
        for pid, ts, ws in d.get('need') or []:
            print('  %-22s type=%-12s writers=%s' % (pid, ts, ','.join(ws)[:40]))
        print()
        print('=== %s · 不适用（%d）===' % (only, len(d.get('internal') or [])))
        for pid, ts, ws in d.get('internal') or []:
            print('  %-22s type=%-12s writers=%s' % (pid, ts, ','.join(ws)[:40]))
        print()
        print('=== %s · 无法判定（%d）===' % (only, len(d.get('unknown') or [])))
        for pid, why in d.get('unknown') or []:
            print('  %-22s %s' % (pid, why))
    else:
        print('=== 按模型（真需要状态位个数）===')
        rank = sorted(detail.items(), key=lambda kv: -len(kv[1]['need']))
        for m, d in rank[:20]:
            if d['need']:
                print('  %-24s need=%-4d internal=%-4d unknown=%d'
                      % (m, len(d['need']), len(d['internal']), len(d['unknown'])))

    return 0


if __name__ == '__main__':
    sys.exit(main())
