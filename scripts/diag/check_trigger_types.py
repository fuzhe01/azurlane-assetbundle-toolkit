#!/usr/bin/env python3
"""S636 查 ougen_8 的判定区触发数据 vs 产品 fireTrigger 实现。

## 用户问题（澄清后）
```
「点击一个判定区，触发的效果与游戏里的不一样。ougen_8中很多判定区都这样」
⇒ 不是可视化位置，是**点击后的行为**与真源不符
⇒ 这属于 D2「点哪儿播哪儿」的核心
```

## 真源依据（live2ddrag.lua / ship_l2d.json）
```
action_trigger.type 的全库分布（S555 实测）：
  {1:74, 2:1915, 3:11, 4:8, 5:1, 6:19, 7:31, 8:1, 9:12, 10:18, 11:29, 12:10, 13:7, 15:9, 16:2}
⇒ 每种 type 对应一种「点击后做什么」，产品必须逐 type 实现
```

## 本脚本
```
① 列出 ougen_8 所有判定区的 action_trigger.type
② 逐 type 查产品是否有对应分支
③ 找出「产品没实现 / 实现错」的 type
```
"""
import collections
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
IDX = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_id.json')
SRC = os.path.join(ROOT, 'gallery_src', 'index.html')
MODEL = 'ougen_8'


def main():
    raw = json.load(open(RAW, encoding='utf-8'))
    tpl = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                      'ship_skin_template.json'), encoding='utf-8'))
    mp = json.load(open(MAP, encoding='utf-8'))

    # 找 ougen_8 的 sid
    sid = None
    for k, v in tpl.items():
        if not isinstance(v, dict):
            continue
        if str(v.get('prefab') or '') == MODEL:
            sid = k
            break
    print('=' * 90)
    print('S636 %s 的判定区触发数据' % MODEL)
    print('=' * 90)
    print('  sid=%r' % sid)

    # 从 ship_l2d 里找该 sid 的行
    rows = []
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        if str(v.get('ship_skin_id')) == str(sid):
            rows.append((k, v))
    print('  真源行数（ship_skin_id 匹配）: %d' % len(rows))

    # 按 action_trigger.type 分类
    c = collections.Counter()
    detail = collections.defaultdict(list)
    for k, v in rows:
        at = v.get('action_trigger')
        if isinstance(at, dict):
            t = at.get('type')
        elif at == '':
            t = '(empty)'
        else:
            t = '(other)'
        c[t] += 1
        if len(detail[t]) < 4:
            detail[t].append((k, v.get('draw_able_name'), v.get('parameter'),
                              at))
    print('\n  action_trigger.type 分布: %s' % dict(c))
    print('')
    for t in sorted(c, key=lambda x: str(x)):
        print('  [%-9s] %d 行' % (t, c[t]))
        for k, draw, pname, at in detail[t]:
            print('      row=%s draw=%-16r param=%-14r at=%s'
                  % (k, draw, pname, json.dumps(at, ensure_ascii=False)[:70]))

    # 产品是否实现各 type
    print('')
    print('=' * 90)
    print('产品对每个 type 的实现情况')
    print('=' * 90)
    src = io.open(SRC, encoding='utf-8', errors='ignore').read()
    lines = src.split('\n')
    for t in sorted(c, key=lambda x: str(x)):
        if t in ('(empty)', '(other)'):
            continue
        # 搜产品里对 type 的引用
        pats = ["type===%s" % t, "type==%s" % t, ".type==%s" % t,
                "=== %s" % t, "case %s:" % t]
        n = sum(src.count(p) for p in pats)
        # 找具体行
        hit = []
        for i, l in enumerate(lines):
            s = l.strip()
            if s.startswith('//') or s.startswith('*'):
                continue
            for p in pats:
                if p in s:
                    hit.append(i + 1)
                    break
        print('  type=%-3s 真源 %3d 行   产品代码层命中 %2d 处 %s'
              % (t, c[t], len(hit), hit[:5] if hit else '⟨无⟩'))
    return 0


if __name__ == '__main__':
    sys.exit(main())