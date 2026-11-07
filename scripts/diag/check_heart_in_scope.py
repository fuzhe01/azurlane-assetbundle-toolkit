#!/usr/bin/env python3
"""S495 判定：第15步「心形不被固定」的红，是否由 §461 初始化 Override 引起？

## 现象
```
❌ 播完 touch_idle24 后参数值应 ≤ 2（最终归宿趋向 0），实测 **10.8**
❌ 第一个采样点不该已经是终值
参数：ougen_8 / ButtHeart1
```

## 待判假设
```
H-A  §461 初始化 Override 把它钉住了
     ⇒ 但 §461 只处理 `mode===1 && start_value!==0` 的行
     ⇒ 若 ougen_8/ButtHeart1 的 start_value == 0 ⇒ **不在范围 ⇒ H-A 不成立**
H-B  其他既有机制（pins / stateApply / 曲线）
```

## 判据（离线即可定）
```
① 真源里 ougen_8 的 ButtHeart1 行：mode / start_value / revert
   start_value == 0 ⇒ H-A 排除（§461 不碰它）
   start_value != 0 ⇒ H-A 可疑，需 A/B
② 若是 H-A：临时移除 §461 后该判据应转绿
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')


def main():
    rows = json.load(open(RAW, encoding='utf-8'))
    print('=' * 78)
    print('S495 ougen_8 / ButtHeart1 真源行（决定 §461 是否碰它）')
    print('=' * 78)
    hits = []
    for k, v in rows.items():
        if not isinstance(v, dict):
            continue
        d = str(v.get('draw_able_name') or '')
        p = str(v.get('parameter') or '')
        if 'buttheart' in d.lower().replace('_', '') or 'buttheart' in p.lower().replace('_', ''):
            hits.append((k, d, p, v.get('mode'), v.get('start_value'), v.get('revert')))
    print('命中 %d 行：' % len(hits))
    for k, d, p, m, sv, rv in hits:
        in_scope = (m == 1 and sv not in (0, 0.0, None, ''))
        print('  id=%-12s draw=%-14s param=%-14s mode=%s start_value=%-6s revert=%-5s'
              % (k, d, p, m, sv, rv))
        print('       §461 范围内（mode==1 && start_value!=0）: **%s**'
              % ('是 ⇒ H-A 可疑' if in_scope else '否 ⇒ §461 不碰它 ⇒ H-A 排除'))
    if not hits:
        print('  ⚠️ 无命中（换个名字找）')
        for k, v in list(rows.items())[:3]:
            print('    sample row:', json.dumps(v, ensure_ascii=False)[:140])
    return 0


if __name__ == '__main__':
    sys.exit(main())