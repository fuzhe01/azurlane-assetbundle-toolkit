#!/usr/bin/env python3
"""S524 离线挑样本：必须「有 costume 条目 + 有 param_drawables 几何 + 被 const 驱动」。

## 上一版失败原因
```
挑中 sailimiye_2/eyeSquintR7 —— 它虽是 switch，但 `__l2CostumeAreaOf` 返回 null
⇒ **没有装扮热区几何**（param_drawables 里可能没有它）
⇒ `__costumeToggle` 找不到盒子 ⇒ toggle 无效 ⇒ 判据不可判
```

## 正确挑法（三个条件必须同时满足）
```
① costume_params.json 里有该参数且 kind=switch
② **param_drawables 里有它且 n_moved > 0**（否则没有热区几何）
③ curve_nature 里有 ≥3 个组以 const 驱动它（才可能进 _skip）
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
G = os.path.join(ROOT, 'Output', 'gallery_v2')
MAP = os.path.join(ROOT, '.diag', 'param_drawables', 'map.json')


def main():
    cp = json.load(open(os.path.join(G, 'costume_params.json'), encoding='utf-8'))
    cn = json.load(open(os.path.join(G, 'curve_nature.json'), encoding='utf-8'))
    mp = {}
    if os.path.isfile(MAP):
        mp = json.load(open(MAP, encoding='utf-8'))

    print('=' * 78)
    print('S524 挑「有装扮几何 + 被 const 驱动」的样本')
    print('=' * 78)
    print('  param_drawables 条目数: %d' % len(mp))

    cands = []
    for model, rows in (cp or {}).items():
        nat = ((cn.get('models') or {}).get(model) or {})
        for r in (rows or []):
            pid = str(r.get('id') or '')
            if not pid or r.get('kind') != 'switch':
                continue
            m = mp.get(pid)
            if not m or not m.get('n_moved'):
                continue
            groups = [g for g, ps in nat.items()
                      if isinstance(ps, dict) and ps.get(pid) == 'const']
            if len(groups) < 3:
                continue
            cands.append((len(groups), model, pid, r.get('label'),
                          m.get('n_moved'), groups[:3]))

    cands.sort(key=lambda x: -x[0])
    print('\n  合格候选 %d 个，TOP 8：' % len(cands))
    for score, model, pid, label, nm, groups in cands[:8]:
        print('    %-16s %-18s %-10s const组=%-4d 驱动件=%-4d %s'
              % (model, pid, label, score, nm, groups))

    if not cands:
        print('\n  ❌ 无合格候选')
        return 1
    best = cands[0]
    print('\n  ⇒ 推荐样本: %s / %s（%s）' % (best[1], best[2], best[3]))
    # 写进一个 json 供探针读取
    out = os.path.join(ROOT, '.diag', 's517_sample.json')
    json.dump({'model': best[1], 'param': best[2], 'label': best[3],
               'n_moved': best[4], 'groups': best[5]},
              io_open(out), ensure_ascii=False)
    print('  已写 %s' % out)
    return 0


def io_open(p):
    return open(p, 'w', encoding='utf-8')


if __name__ == '__main__':
    sys.exit(main())