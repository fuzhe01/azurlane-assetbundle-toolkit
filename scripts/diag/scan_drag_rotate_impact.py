#!/usr/bin/env python3
"""统计 dragGroupOf 轮转兜底的影响面（A）。

## 背景
`dragGroupOf(name)` 第三段是**编号轮转猜动作**（index.html:12083-12088）：
    ds = 该模型所有 touch_dragN 组
    return ds[(N-1) % ds.length]
真源 `live2d.lua onPointDown` 只有 `GetDragPart()` 命中 dragParts 才 startDrag，
**命中不到就什么都不做**。

## 本脚本判定「会走到轮转」的条件（与页面代码逐条对应）
```
① 模型有 TouchDragN 标记件（moc3 drawable 或 model3 HitAreas 里出现）
② ship_l2d_map 里**没有**该区的条目（否则 actionFor 能查到，不进兜底）
③ groups.includes('TouchDragN') 与 groups.includes('touch_dragN') 都为假
   （归一化那一步也救不回来）
⇒ 满足三条才会 `ds[(N-1)%len]`
```
## 输出
```
每模型：会轮转的区 + 猜成的组 + 该组是否真实存在
汇总：区数 / 模型数 / 其中「猜到的组存在」（静默播错）vs「猜不到」（返 null）
```
"""
import json
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import paths as P                      # noqa: E402

GAL = os.path.join(P.OUT, 'gallery_v2')


def load_json(p, default=None):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return default if default is not None else {}


def main():
    ship_map = load_json(os.path.join(GAL, 'ship_l2d_map.json'))
    l2d_root = os.path.join(P.OUT, 'Live2D')

    models = [d for d in os.listdir(l2d_root)
              if os.path.isdir(os.path.join(l2d_root, d))]
    print('扫描 %d 个模型…' % len(models))

    rows = []
    n_area = 0
    n_guess_ok = 0
    n_guess_null = 0

    for m in models:
        md = os.path.join(l2d_root, m, 'motion')
        m3 = os.path.join(l2d_root, m, m + '.model3.json')
        if not os.path.isdir(md):
            continue
        # 该模型的动作组
        groups = set()
        for f in os.listdir(md):
            if f.endswith('.motion3.json'):
                groups.add(f[:-len('.motion3.json')])
        # 该模型的 TouchDrag* 标记件（model3 HitAreas 是权威登记处）
        areas = []
        try:
            j = json.load(open(m3, encoding='utf-8'))
            for h in (j.get('HitAreas') or []):
                nm = str(h.get('Id') or h.get('Name') or '')
                if re.match(r'^touch_?drag_?\d+$', nm, re.I):
                    areas.append(nm)
        except Exception:
            pass
        if not areas:
            continue
        # 真源表里该模型有哪些 draw 条目
        cfg_draws = set()
        for r in (ship_map.get(m) or []):
            d = str(r.get('draw') or '')
            if d:
                cfg_draws.add(d.lower())
                cfg_draws.add(re.sub(r'[_-]', '', d.lower()))

        ds = sorted(g for g in groups if re.match(r'^touch_drag\d+$', g, re.I))
        for a in areas:
            key1 = a.lower()
            key2 = re.sub(r'[_-]', '', key1)
            if key1 in cfg_draws or key2 in cfg_draws:
                continue                                  # ② 查表能查到 ⇒ 不走兜底
            if a in groups or ('touch_drag' + (re.search(r'(\d+)$', a).group(1)
                                               if re.search(r'(\d+)$', a) else '')
                               ) in groups:
                continue                                  # ①② 同名/归一化命中
            # 走到轮转
            n_area += 1
            k = int((re.search(r'(\d+)$', a) or [None, '1'])[1])
            if not ds:
                n_guess_null += 1
                rows.append((m, a, '(无 drag 组 ⇒ 返回 null)', False))
                continue
            guess = ds[(k - 1) % len(ds)]
            ok = guess in groups
            n_guess_ok += 1
            rows.append((m, a, guess, ok))

    print('\n=== 会走轮转兜底的区：%d 个 / 涉及 %d 个模型 ===' % (n_area, len({r[0] for r in rows})))
    print('  猜到一个存在的组（会静默播错动作）: %d' % n_guess_ok)
    print('  猜不到（返回 null，点了没反应）    : %d' % n_guess_null)
    print()
    if rows:
        print('%-26s %-14s %-24s %s' % ('模型', '被点的区', '轮转猜成', '组存在?'))
        for r in rows[:60]:
            print('  %-24s %-14s %-24s %s' % (r[0], r[1], r[2], '是' if r[3] else '否'))
        if len(rows) > 60:
            print('  … 共 %d 条（只显示前 60）' % len(rows))

    out = os.path.join(P.ROOT, '.diag', 'drag_rotate_impact.json')
    json.dump([{'model': r[0], 'area': r[1], 'guess': r[2], 'exists': r[3]} for r in rows],
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n→ %s' % out)


if __name__ == '__main__':
    main()