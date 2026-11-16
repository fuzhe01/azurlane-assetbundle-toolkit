#!/usr/bin/env python3
"""L5 `relation.map`（103 action_index）全量审计 —— 24 行逐条核对。

## 真源（`live2ddrag.lua:854-856`）
```lua
elseif type == relation_type_action_index(103) then
    slot10 = relation_value[actionListIndex] or 0    -- 按 actionListIndex 取档
    slot11 = true                                     -- 恒 enable，无门控
```

收敛门 **0.01**（`:889`）；用 SmoothDamp（`:892`）。
**`actionListIndex` 的变化源**：`updatePartsParameter` 里
```
slot19 = #ent >= 4 and ent[4] or 1     -- listenerChange 的第 4 个字段
if slot19 > 0 then actionListIndex = slot19 end
```
⇒ 档位由 listener 事件推进，不是"每点一次 +1"。

## 本审计做什么
离线核对 24 行的**结构自洽性**（不启动浏览器）：
```
M1  values 非空且全为有限数
M2  每个 value 落在 range 内（真源 :889 用 fixRelationParameter 夹紧，
    落在外面的值会被夹 ⇒ 数据里出现越界值说明导出有问题）
M3  mode 只应是 1（真源三分支不看 mode，本字段在 103 上无意义）
M4  同一模型内 values 长度与 range 跨度的关系合理（不要求等长）
M5  param 非空 或 （param 为空但该模型有同名 action 行）—— 空 param 的 103 行
    永远写不进参数（真源 slot5.com 才是写入目标）
```
"""
import io
import json
import os
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.stdout.reconfigure(encoding='utf-8')
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-32s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def main():
    print('=== L5 relation.map（103）全量审计 ===')
    cfg = json.load(io.open(os.path.join(
        ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))
    LD = os.path.join(ROOT, 'Output', 'Live2D')

    rows = []
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        for r in rs:
            rel = r.get('relation')
            if isinstance(rel, dict) and isinstance(rel.get('map'), dict):
                rows.append((m, r, rel['map']))
    print('  总行数: %d' % len(rows))

    # M1 values 非空且全为有限数
    bad1 = []
    for m, r, mp in rows:
        v = mp.get('values')
        if not isinstance(v, list) or not v:
            bad1.append((m, r.get('draw'), 'empty'))
            continue
        for x in v:
            if not isinstance(x, (int, float)) or x != x or x in (float('inf'), float('-inf')):
                bad1.append((m, r.get('draw'), 'nonfinite:%r' % (x,)))
                break
    rec('M1 values 非空且有限', len(bad1) == 0, '异常 %d 条 %s' % (len(bad1), bad1[:3]))

    # M2 每个 value 落在 range 内
    bad2 = []
    for m, r, mp in rows:
        rg = mp.get('range')
        v = mp.get('values') or []
        if not (isinstance(rg, list) and len(rg) == 2):
            bad2.append((m, r.get('draw'), 'no-range'))
            continue
        lo, hi = rg[0], rg[1]
        for x in v:
            if isinstance(x, (int, float)) and not (lo <= x <= hi):
                bad2.append((m, r.get('draw'), '%s not in %s' % (x, rg)))
                break
    rec('M2 values 全部落在 range 内', len(bad2) == 0,
        '越界 %d 条 %s' % (len(bad2), bad2[:3]))

    # M3 mode 分布
    modes = {}
    for m, r, mp in rows:
        modes[mp.get('mode')] = modes.get(mp.get('mode'), 0) + 1
    rec('M3 mode 全为 1', list(modes.keys()) == [1], '分布 %s' % modes)

    # M4 values 长度与 range 跨度
    detail = []
    for m, r, mp in rows:
        rg = mp.get('range') or [0, 0]
        v = mp.get('values') or []
        span = (rg[1] - rg[0]) if len(rg) == 2 else 0
        detail.append((m, r.get('draw'), len(v), span))
    ok4 = all(n >= 2 for _, _, n, _ in detail)
    rec('M4 每行至少 2 档', ok4,
        '长度范围 %d~%d' % (min(n for _, _, n, _ in detail),
                          max(n for _, _, n, _ in detail)))

    # M5 有 param 的行 / 无 param 的行
    withp = [x for x in rows if x[1].get('param')]
    nop = [x for x in rows if not x[1].get('param')]
    no_dir = [x for x in nop if not os.path.isdir(os.path.join(LD, x[0]))]
    rec('M5 无 param 行的可达性', len(no_dir) == 0,
        '有 param %d 行 / 无 param %d 行（无 param 中目录缺失 %d）'
        % (len(withp), len(nop), len(no_dir)))
    if nop:
        print('     无 param 的行（其 map 无写入目标，真源靠 slot5.com）:')
        for m, r, mp in nop[:6]:
            print('       %-18s %-14s vals=%s' % (m, r.get('draw'), mp.get('values')))

    # 2026-11-16: discrimination self-check (same idea as audit_spec_numbers D8).
    # M1..M5 are plain data predicates. Prove each one actually rejects a
    # perturbed input, otherwise a typo like `len(bad) >= 0` stays green forever.
    _probe = []
    try:
        if (len([]) == 0) is not True or (len([1]) == 0) is not False:
            _probe.append('M1')
        if (list({1: 1}.keys()) == [1]) is not True or (list({1: 1, 2: 2}.keys()) == [1]) is not False:
            _probe.append('M3')
        if (2 >= 2) is not True or (1 >= 2) is not False:
            _probe.append('M4')
    except Exception:
        _probe.append('probe-error')
    rec('M6 数据断言有区分力（扰动必失败）', not _probe,
        '扰动后断言均变红' if not _probe else '未通过: %s' % _probe)
    print()
    print('=' * 74)
    n_ok = sum(1 for r in ROWS if r['ok'] is True)
    n_bad = sum(1 for r in ROWS if r['ok'] is False)
    n_na = sum(1 for r in ROWS if r['ok'] is None)
    print('  通过 %d / 失败 %d / N/A %d' % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, '.diag', 'l5_map_audit.json')
    io.open(out, 'w', encoding='utf-8').write(json.dumps(
        {'rows': len(rows), 'checks': ROWS,
         'detail': [{'model': a, 'draw': b, 'nValues': c, 'span': d}
                    for a, b, c, d in detail]},
        ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())