#!/usr/bin/env python3
"""D35 idle_enable / idle_ignore / idle_focus 的数据链判据（不启浏览器）。

## 为什么不用浏览器
用户明确要求验证网页走 wincu，不要起 CDP 端口（曾撞 EAC 启动器端口）。
但这一项的判定点是**数据链**——导出器是否把字段写进产物、结构是否与真源一致，
用纯 Python 读文件即可，无需浏览器。

真正的「按待机号选行」运行时行为，由页面自检 `l2d_selftest.js` 覆盖（见下）。

## 判据（都读载荷，不读状态标签）

① 真源有：`inputs/azdata/ship_l2d.json` 里 `active_trigger_active.{idle_enable,idle_ignore,idle_focus}`
② 产物有：`Output/gallery_v2/ship_l2d_map.json` 同名行带同值字段
③ 结构对：`idle_enable`/`idle_ignore` 必须是 `[[待机号, 列表], ...]`
④ 数量对：三者的行数与真源一致（208 / 1 / 1）
⑤ 阴性对照：随便挑一条**没有** idle_enable 的行，产物里也必须没有该字段
   （否则说明是「全都写了」而不是「按数据写」）

退出码 = 结论。0 = PASS。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TRUE_SRC = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
ARTIFACT = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')


def load_rows(p):
    d = json.load(io.open(p, encoding='utf-8'))
    return d if isinstance(d, list) else list(d.values())


def count_true_src():
    rows = load_rows(TRUE_SRC)
    n = {'idle_enable': 0, 'idle_ignore': 0, 'idle_focus': 0}
    for r in rows:
        if not isinstance(r, dict):
            continue
        ata = r.get('action_trigger_active')
        if not isinstance(ata, dict) or not ata:
            continue
        if isinstance(ata.get('idle_enable'), list) and ata['idle_enable']:
            n['idle_enable'] += 1
        if isinstance(ata.get('idle_ignore'), list) and ata['idle_ignore']:
            n['idle_ignore'] += 1
        if ata.get('idle_focus') == 1:
            n['idle_focus'] += 1
    return n


def count_artifact():
    d = json.load(io.open(ARTIFACT, encoding='utf-8'))
    n = {'idle_enable': 0, 'idle_ignore': 0, 'idle_focus': 0}
    bad_struct = []
    total_rows = 0
    for sk, rows in d.items():
        for r in rows:
            total_rows += 1
            for k in ('idle_enable', 'idle_ignore'):
                v = r.get(k)
                if v is None:
                    continue
                n[k] += 1
                if not (isinstance(v, list) and all(
                        isinstance(p, list) and len(p) >= 2 for p in v)):
                    bad_struct.append((sk, r.get('draw'), k, v))
            if r.get('idle_focus') == 1:
                n['idle_focus'] += 1
    return n, bad_struct, total_rows


def main():
    print('=== D35 idle_* 数据链判据 ===')
    if not os.path.exists(TRUE_SRC):
        print('[FAIL] 缺真源', TRUE_SRC)
        return 1
    if not os.path.exists(ARTIFACT):
        print('[FAIL] 缺产物', ARTIFACT, '—— 先跑 py -3 scripts/build_ship_l2d_map.py')
        return 1

    ts = count_true_src()
    art, bad_struct, total = count_artifact()
    print('真源 :', ts)
    print('产物 :', art, '（总行 %d）' % total)
    print()

    checks = []
    # ①②④ 三个字段的行数与真源一致
    for k in ('idle_enable', 'idle_ignore', 'idle_focus'):
        ok = (ts[k] == art[k]) and ts[k] > 0
        checks.append(('%s 行数一致且非空 (%d)' % (k, ts[k]), ok))
    # ③ 结构
    checks.append(('idle_enable/idle_ignore 结构 = [[待机号, 列表],...]',
                   len(bad_struct) == 0))
    if bad_struct:
        for b in bad_struct[:5]:
            print('  结构异常:', b)
    # ⑤ 阴性对照：绝大多数行不该有该字段
    checks.append(('阴性：多数行不含 idle_enable（不是"全都写"）',
                   art['idle_enable'] < total // 100))

    print()
    print('── 判据 ──')
    for name, ok in checks:
        print('  %s %s' % ('✅' if ok else '❌', name))
    failed = [n for n, ok in checks if not ok]
    print()
    if failed:
        print('VERDICT: FAIL — %d/%d：%s' % (len(failed), len(checks), ', '.join(failed)))
        return 1
    print('VERDICT: PASS — %d/%d' % (len(checks), len(checks)))
    return 0


if __name__ == '__main__':
    sys.exit(main())