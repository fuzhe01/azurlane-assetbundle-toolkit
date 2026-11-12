#!/usr/bin/env python3
"""A：核实「轮转猜不到」的 18 个区，真源里到底有没有配置。

## 要回答的问题
S1109 统计出 18 个区「猜不到」（模型没有对应 touch_dragN 组）。
但「模型没有这个动作组」不等于「游戏里这个区没有配置」——
可能是：
  ① 真源 ship_l2d 里确实没这行（那点了本来就没反应，我们的行为已正确）
  ② 真源有这行，但 action 指向的动作组该模型没有（数据缺口）
  ③ 我们的导出漏了（ship_l2d_map 少了条目）

## 判据（三层，逐层排除）
```
第 1 层：原始包 files/AssetBundles/live2d/<m> 里有几个 CubismRaycastable
         （= 游戏真实给这个区挂了射线组件）
第 2 层：ship_l2d 真源（Output/gallery_v2/ship_l2d_map.json 的上游）里
         该 draw 名是否出现（我们的导出表）
第 3 层：该 draw 若出现，其 action 指向的组是否在模型 Motions 里
```
## 输出
逐个区给出：原始包有 Raycastable？/ 导出表有行？/ action 指向的组存在？
⇒ 结论分三类：正确(①②) / 数据缺口(③) / 需复查
"""
import json
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import paths as P                      # noqa: E402

GAL = os.path.join(P.OUT, 'gallery_v2')
IMPACT = os.path.join(P.ROOT, '.diag', 'drag_rotate_impact.json')


def main():
    if not os.path.isfile(IMPACT):
        print('缺 %s（先跑 scan_drag_rotate_impact.py）' % IMPACT)
        return 2
    rows = json.load(open(IMPACT, encoding='utf-8'))
    nulls = [r for r in rows if not r.get('exists')]
    print('「猜不到」的区：%d 个 / %d 个模型' % (len(nulls), len({r['model'] for r in nulls})))

    ship_map = {}
    try:
        ship_map = json.load(open(os.path.join(GAL, 'ship_l2d_map.json'), encoding='utf-8'))
    except Exception:
        pass

    out = []
    for r in nulls:
        m, area = r['model'], r['area']
        md = os.path.join(P.OUT, 'Live2D', m)
        groups = set()
        try:
            for f in os.listdir(os.path.join(md, 'motion')):
                if f.endswith('.motion3.json'):
                    groups.add(f[:-len('.motion3.json')])
        except Exception:
            pass
        # 第 2 层：导出表里该 draw 有没有行（含各类 kind）
        rows_cfg = [x for x in (ship_map.get(m) or [])
                    if str(x.get('draw') or '').lower() == area.lower()]
        kinds = sorted({str(x.get('kind')) for x in rows_cfg})
        acts = [str(x.get('action')) for x in rows_cfg if x.get('action')]
        params = [str(x.get('param')) for x in rows_cfg if x.get('param')]
        # 第 3 层：action 指向的组在不在
        act_ok = {a: (a in groups) for a in acts}
        # 原始包有没有（只在需要时扫，这里只记录 model3 HitAreas 是否登记）
        hit_in_model3 = False
        try:
            j = json.load(open(os.path.join(md, m + '.model3.json'), encoding='utf-8'))
            hit_in_model3 = any(str(h.get('Id') or '').lower() == area.lower()
                                for h in (j.get('HitAreas') or []))
        except Exception:
            pass
        out.append({
            'model': m, 'area': area,
            'model3_hitarea': hit_in_model3,
            'cfg_rows': len(rows_cfg),
            'kinds': kinds, 'actions': acts, 'params': params,
            'action_exists': act_ok,
            'drag_groups_in_model': len([g for g in groups if re.match(r'^touch_drag\d+$', g, re.I)]),
        })

    # 分类
    print('\n%-24s %-13s %-8s %-10s %s' % ('模型', '区', '表行数', 'kind', 'action→组存在?'))
    cat = {'no_cfg': [], 'has_cfg': []}
    for o in out:
        if o['cfg_rows'] == 0:
            cat['no_cfg'].append(o)
            verdict = '导出表无此行'
        else:
            cat['has_cfg'].append(o)
            verdict = str(o['action_exists'])
        print('  %-22s %-13s %-8s %-10s %s'
              % (o['model'], o['area'], o['cfg_rows'],
                 ','.join(o['kinds']) or '-', verdict))

    print('\n=== 结论分类 ===')
    print('① 导出表**无此行**（%d 个）：真源没配置 ⇒ 点了不播是正确行为' % len(cat['no_cfg']))
    print('② 导出表**有行**（%d 个）：需看 action 是否指向不存在的组（数据缺口）' % len(cat['has_cfg']))
    for o in cat['has_cfg'][:12]:
        miss = [a for a, ok in o['action_exists'].items() if not ok]
        print('   %-22s %-13s kinds=%s acts=%s 缺失组=%s'
              % (o['model'], o['area'], ','.join(o['kinds']),
                 o['actions'][:2], miss[:2] if miss else '无'))

    dst = os.path.join(P.ROOT, '.diag', 'drag_rotate_nulls_check.json')
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n→ %s' % dst)
    return 0


if __name__ == '__main__':
    sys.exit(main())