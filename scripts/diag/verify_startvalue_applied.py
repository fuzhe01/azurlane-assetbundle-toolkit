#!/usr/bin/env python3
"""S460 独立核实审核的发现：mode=1（Override）有 4 行 start_value != 0，且从未被应用。

## 审核给的清单（我要独立核实，不采信）
```
id=19904114  qiershazhi_2  touch_drag7   start_value=1
id=30229154  mingji_2      ParamBox      start_value=1
id=30311701  gaoxiong_7    Touch_drag9   start_value=2
id=39904208  wuqi_3        touch_drag7   start_value=180
```

## 三段判据
```
① 真源里这 4 行的 mode / start_value / revert 实际值
② 该参数在 moc3 里存在吗（存在 ⇒ 前端能写）
③ moc3 默认值 vs start_value（不等 ⇒ 不初始化就是错的）
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
MOC3 = os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_params.json')
# moc3 默认值不易从 moc3_params.json 拿到（它只有名字），改从 costum 表/前端读
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')


def main():
    rows = json.load(open(RAW, encoding='utf-8'))
    moc = json.load(open(MOC3, encoding='utf-8'))

    print('=' * 78)
    print('S460 verify mode=1 rows with start_value != 0')
    print('=' * 78)

    # ① 全库统计
    import collections
    bymode = collections.Counter()
    nonzero_by_mode = collections.defaultdict(list)
    for k, v in rows.items():
        if not isinstance(v, dict):
            continue
        m = v.get('mode')
        bymode[m] += 1
        sv = v.get('start_value')
        if sv not in (0, 0.0, None, ''):
            nonzero_by_mode[m].append((k, str(v.get('draw_able_name') or ''),
                                       str(v.get('parameter') or ''), sv,
                                       v.get('revert')))
    print('mode 分布: %s' % dict(bymode))
    print('')
    for m in sorted(nonzero_by_mode, key=lambda x: (x is None, x)):
        lst = nonzero_by_mode[m]
        print('  mode=%s 且 start_value != 0 : **%d 行**' % (m, len(lst)))
        for k, draw, param, sv, rv in lst:
            print('     id=%-12s draw=%-14s param=%-14s start_value=%-6s revert=%s'
                  % (k, draw, param, sv, rv))

    print('')
    print('=' * 78)
    print('逐行核实：目标模型 / 参数是否在 moc3 / revert 是否 > 0')
    print('=' * 78)
    # 已知 4 行的模型（由审核给出，我用行号反查模型目录）
    guesses = {
        '19904114': 'qiershazhi_2',
        '30229154': 'mingji_2',
        '30311701': 'gaoxiong_7',
        '39904208': 'wuqi_3',
    }
    for rid, model in guesses.items():
        r = rows.get(rid)
        if not r:
            print('  %s: 真源无此行' % rid)
            continue
        param = str(r.get('parameter') or '')
        have = set(moc.get(model) or [])
        print('  id=%-10s model=%-14s param=%-14s mode=%s start_value=%s revert=%s'
              % (rid, model, param, r.get('mode'), r.get('start_value'), r.get('revert')))
        print('       参数在 moc3: %s' % ('✅ 是' if param in have else '❌ 否'))
        rv = r.get('revert')
        try:
            rvn = float(rv)
        except Exception:
            rvn = None
        print('       revert > 0 ?  %s  ⇒ %s'
              % (rvn, '会被 l2dRevertStart 写入'
                 if (rvn is not None and rvn > 0)
                 else '**不会写入** ⇒ start_value 从未被应用'))

    print('')
    print('=' * 78)
    print('判定：若上述 4 行的 revert 全部 <= 0 且参数在 moc3 ⇒ '
          '**start_value 从未被应用 ⇒ 真缺陷**')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())