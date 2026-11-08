#!/usr/bin/env python3
"""S738 修正 change 前置统计（S737 解析错 ⇒ 结论作废）。

## 我 S737 的错（必须记录）
```
我假设 `listener_data.change` 是 {param: ...} 形式 ⇒ 按参数名解析
⇒ **0 命中** ⇒ 输出"全部单行 ⇒ 可以接" ⇒ **假绿**（分母是 0）

实际结构（S738 实测）：
  {"change": [[2, [1], 0]], "type": 3}
  {"change": [[1, ["touch_drag1"], 0.35], [2, ["touch_idle24"], 0]], "type": 1}
⇒ 每个 entry = `[op, [名字列表], 值]`
   · op = 1 相对 / 2 绝对（与 live2ddrag.lua:137-171 一致）
   · 名字是**动作组名**（touch_drag1 / touch_idle24），**不是参数名**
   · 值 = 目标值
```

## ⇒ 判据必须改
```
"change 写的是参数"这个前提**是错的** ⇒ "单行参数判据"对它不适用
⇒ 正确的前置统计应该是：
   ① change 涉及哪些**动作组**
   ② 这些动作组的曲线驱动哪些**参数**
   ③ 那些参数里有多少是多行
⇒ 本脚本先做 ①②（③ 需要读 motion 曲线，量大，先给规模）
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
    tpl = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                      'ship_skin_template.json'), encoding='utf-8'))

    print('=' * 94)
    print('S738 change 前置统计（修正 S737 的解析错）')
    print('=' * 94)

    sid2pf = {}
    for k, v in tpl.items():
        if isinstance(v, dict) and v.get('prefab'):
            sid2pf[str(k)] = str(v.get('prefab'))

    print('\n【① change 的真实结构统计】')
    rows = []
    ops = collections.Counter()
    names = collections.Counter()
    types = collections.Counter()
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        ld = v.get('listener_data')
        if not ld:
            continue
        if isinstance(ld, str):
            try:
                ld = json.loads(ld)
            except Exception:
                continue
        types[ld.get('type')] += 1
        ch = ld.get('change') or []
        entries = []
        for e in ch:
            if not isinstance(e, list) or len(e) < 3:
                continue
            op, nl, val = e[0], e[1], e[2]
            ops[op] += 1
            nm_list = nl if isinstance(nl, list) else [nl]
            for nm in nm_list:
                names[str(nm)] += 1
            entries.append((op, nm_list, val))
        rows.append((k, v.get('ship_skin_id'), ld.get('type'), entries))

    print('  listener_data 行数: **%d**（与记录一致）' % len(rows))
    print('  listener_data.type 分布: %s' % dict(types))
    print('  change entry 的 op 分布: %s' % dict(ops))
    print('  涉及的不同名字数: **%d**' % len(names))
    print('  出现最多的（前 12）:')
    for nm, n in names.most_common(12):
        print('    %-24s %d 次' % (nm, n))

    # ② 这些名字是动作组还是参数？
    print('\n【② 这些名字的性质：动作组 vs 参数】')
    mp_params = set()
    mp_actions = set()
    for model, mrows in mp.items():
        for r in (mrows or []):
            p = str(r.get('param') or '')
            if p and p != 'empty':
                mp_params.add(p.lower())
            a = r.get('action')
            if a:
                mp_actions.add(str(a).lower())
    as_param = sum(1 for nm in names if nm.lower() in mp_params)
    as_action = sum(1 for nm in names if nm.lower() in mp_actions)
    neither = sum(1 for nm in names
                  if nm.lower() not in mp_params and nm.lower() not in mp_actions)
    print('  在 map 里作为 **param** 出现: %d' % as_param)
    print('  在 map 里作为 **action** 出现: **%d**' % as_action)
    print('  两者都不是: %d' % neither)
    print('')
    if as_action > as_param:
        print('  ⇒ **多数是动作组名**（与我 S737 的假设相反）⇒ "单行参数判据"不适用')
    else:
        print('  ⇒ 多数是参数名 ⇒ 原判据方向对（但解析方式仍要改）')

    # ③ 按 (模型, 参数) 判单行——只对"确实在 map 里作为 param"的那些
    print('\n【③ 若按参数判（仅对确实为 param 的名字）】')
    pair_smooth = collections.defaultdict(set)
    for model, mrows in mp.items():
        for r in (mrows or []):
            p = str(r.get('param') or '')
            s = r.get('smooth')
            if p and p != 'empty' and isinstance(s, (int, float)):
                pair_smooth[(model, p)].add(s)
    single = multi = unknown = 0
    multi_list = []
    for k, sid, ty, entries in rows:
        model = sid2pf.get(str(sid))
        if not model:
            continue
        for op, nl, val in entries:
            for nm in nl:
                if str(nm).lower() not in mp_params:
                    continue
                ss = pair_smooth.get((model, str(nm)))
                if not ss:
                    unknown += 1
                elif len(ss) > 1:
                    multi += 1
                    multi_list.append((model, str(nm), sorted(ss)))
                else:
                    single += 1
    print('  单行 %d / 多行 %d / 查不到 %d' % (single, multi, unknown))
    for m, p, ss in multi_list[:10]:
        print('    多行: %-22s %-20s %s' % (m, p, ss))
    if single + multi + unknown == 0:
        print('  ⇒ **0 命中 ⇒ change 不直接写参数，不需要"单行参数判据"**')
        print('     ⇒ 前置统计的正确形态应是「change 涉及的动作组 → 其曲线驱动的参数」')
        print('     ⇒ 而那一步需要读 motion 曲线（量大）')
        print('')
        print('  ⚠️ **S737 的"可以接"结论作废**（分母是 0 的假绿）')

    print('')
    print('=' * 94)
    print('⇒ 结论')
    print('=' * 94)
    print('  · change entry = `[op, [动作组名], 值]`（op:1 相对 / 2 绝对）')
    print('  · 它指向**动作组**，不直接指向参数')
    print('  · 所以"平滑层白名单"应该按「动作组播放时写哪些参数」来定，')
    print('    而不是按 change 里的名字定')
    print('  · ⇒ 接 change 的前置工作量**比原估计大**：需要先建')
    print('    「动作组 → 曲线参数」映射，再判那些参数的单行性')
    return 0


if __name__ == '__main__':
    sys.exit(main())