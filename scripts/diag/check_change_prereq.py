#!/usr/bin/env python3
"""S737 审核 P1-①：接 change 通道的前置统计。

## 审核的启动判据
```
「先统计『change 60 行涉及的参数里，有多少是单行（可用 c 方案）』
  · 全部单行 ⇒ 可以接
  · 有多行   ⇒ 必须先做 (a)」
```

## 本脚本
```
① 找出 listener_data.change 非空的 60 行（type=1/2/3）
② 统计它们涉及的 parameter
③ 对每个 (模型, parameter) 判是否单行（S733 的二元组判据）
④ 给出结论：可接 / 需先做 (a)
```
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')


def main():
    raw = json.load(open(RAW, encoding='utf-8'))
    mp = json.load(open(MAP, encoding='utf-8'))

    print('=' * 94)
    print('S737 接 change 通道的前置统计')
    print('=' * 94)

    # ① 找 listener_data 非空的行
    rows = []
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        ld = v.get('listener_data')
        if not ld:
            continue
        at = v.get('action_trigger')
        t = at.get('type') if isinstance(at, dict) else None
        rows.append((k, v, t, ld))
    print('\n【① listener_data 非空的行】')
    print('  总数: **%d**' % len(rows))
    c = collections.Counter(t for _, _, t, _ in rows)
    print('  按 action_trigger.type: %s' % dict(c))

    # ② 解析 change 里的参数名
    print('\n【② change 涉及的参数名】')
    params = collections.Counter()
    per_row = []
    for k, v, t, ld in rows:
        try:
            d = ld if isinstance(ld, dict) else json.loads(ld)
        except Exception:
            continue
        lst = d.get('change') or d.get('list') or []
        if isinstance(lst, dict):
            lst = [lst]
        names = []
        for e in (lst or []):
            if not isinstance(e, dict):
                continue
            nm = e.get('param') or e.get('parameter') or e.get('name')
            if nm:
                names.append(str(nm))
        if names:
            per_row.append((k, v.get('ship_skin_id'), names))
            for nm in names:
                params[nm] += 1
    print('  有 change 参数的行: %d' % len(per_row))
    print('  不同参数名: %d' % len(params))
    print('  出现最多的（前 10）:')
    for p, n in params.most_common(10):
        print('    %-24s %d 次' % (p, n))

    # ③ 按 (模型, 参数) 判单行
    print('\n【③ 按 (模型, 参数) 判单行】')
    # 建 sid → prefab
    tpl = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                      'ship_skin_template.json'), encoding='utf-8'))
    sid2pf = {}
    for k, v in tpl.items():
        if isinstance(v, dict) and v.get('prefab'):
            sid2pf[str(k)] = str(v.get('prefab'))

    # map: (model, param) -> {smooth...}
    pair_smooth = collections.defaultdict(set)
    for model, mrows in mp.items():
        for r in (mrows or []):
            p = str(r.get('param') or '')
            s = r.get('smooth')
            if p and p != 'empty' and isinstance(s, (int, float)):
                pair_smooth[(model, p)].add(s)

    single = multi = unknown = 0
    multi_list = []
    for k, sid, names in per_row:
        model = sid2pf.get(str(sid))
        if not model:
            unknown += 1
            continue
        for nm in names:
            key = (model, nm)
            ss = pair_smooth.get(key)
            if not ss:
                unknown += 1
            elif len(ss) > 1:
                multi += 1
                multi_list.append((model, nm, sorted(ss)))
            else:
                single += 1
    tot = single + multi + unknown
    print('  单行（可启用 c 方案）: **%d**' % single)
    print('  多行（需 (a) 方案）  : **%d**' % multi)
    print('  map 里查不到（非 circle 行）: **%d**' % unknown)
    if multi_list:
        print('  多行明细:')
        for m, p, ss in multi_list[:12]:
            print('    %-22s %-20s smooth=%s' % (m, p, ss))

    print('')
    print('=' * 94)
    print('⇒ 结论')
    print('=' * 94)
    if multi == 0:
        print('  ✅ **全部单行（或多行=0）⇒ 可以接 change 通道**')
    else:
        print('  ⚠️ **有 %d 个多行 ⇒ 按理需先做 (a) 方案**' % multi)
        print('     但若占比极小（如 <5%%）⇒ 可考虑"多行的那几个单独排除"')
    print('')
    print('  ⚠️ 另注：接 change 还要求「role 所在的 execL 缺陷」先修（见 2.10.5 ①）')
    print('     即：`execL(tgt,v,prio)` 把 paramExec **对象**当函数调用 ⇒ 抛 TypeError')
    print('     ⇒ 这一步与平滑层**独立**，两者都要做')
    return 0


if __name__ == '__main__':
    sys.exit(main())