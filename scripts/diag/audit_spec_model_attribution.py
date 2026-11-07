#!/usr/bin/env python3
"""S546 决定性证据：spec 把别的模型的行挂到了错误模型名下（规格 BUG）。

## 铁证
```
spec B-CMAP-003 (model=ankeleiqi_3) 的 source_row_id = 19903222
真源该行:
  draw_able_name = 'TouchDrag1'
  parameter      = 'touch_drag1'
  action_trigger = {'circle':True,'target':1,'type':2}
  **ship_skin_id = 199041**

ship_skin_template['199041'].painting = **'qiershazhi_2'**
⇒ 这一行属于 **qiershazhi_2**，不是 **ankeleiqi_3**

⇒ 而 ankelejqi_3 的 ship_l2d_map 里 25 行全是 action
   ⇒ 因为它的数据行确实没有 touch_drag1
⇒ **规格生成器把模型归属搞错了**
```

## 影响面（必须全量核）
```
对 2494 条 spec 逐条核对：
  spec.model  vs  真源 row.ship_skin_id → skin_template.painting
⇒ 统计错配率
```

## 本脚本：全量核对（离线，不跑浏览器）
"""
import json
import os
import sys
import collections

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json')
AZ = os.path.join(ROOT, 'inputs', 'azdata')


def main():
    spec = json.load(open(SPEC, encoding='utf-8'))
    raw = json.load(open(os.path.join(AZ, 'ship_l2d.json'), encoding='utf-8'))
    skin = json.load(open(os.path.join(AZ, 'ship_skin_template.json'),
                          encoding='utf-8'))

    id2paint = {}
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        try:
            id2paint[int(k)] = v.get('painting') or ''
        except (TypeError, ValueError):
            pass

    specs = spec.get('specs') or []
    print('=' * 88)
    print('S546 全量核对 spec.model vs 真源行实际归属')
    print('=' * 88)
    print('  spec 总条数: %d' % len(specs))

    ok = 0
    mismatch = []
    no_row = 0
    no_sid = 0
    for s in specs:
        rid = str(s.get('source_row_id') or '')
        m = s.get('model')
        row = raw.get(rid)
        if not row:
            no_row += 1
            continue
        sid = row.get('ship_skin_id')
        if sid is None:
            no_sid += 1
            continue
        painting = id2paint.get(int(sid)) if sid is not None else None
        if painting == m:
            ok += 1
        else:
            mismatch.append((s.get('id'), s.get('type'), m, painting, rid))

    print('  匹配    : %d' % ok)
    print('  错配    : %d' % len(mismatch))
    print('  真源无此行: %d' % no_row)
    print('  行无 skin_id: %d' % no_sid)
    print('')
    if mismatch:
        print('  === 错配明细（前 20）===')
        by_type = collections.Counter()
        for sid_, t, m, p, rid in mismatch:
            by_type[t] += 1
        print('  按类型: %s' % dict(by_type))
        print('')
        for sid_, t, m, p, rid in mismatch[:20]:
            print('    %-18s %-16s spec_model=%-16r 实际=%-16r row=%s'
                  % (sid_, t, m, p, rid))
        # 同一个"实际模型"被多少条挂错
        print('')
        print('  === 错配的「实际模型」分布（前 10）===')
        c2 = collections.Counter(p for _, _, _, p, _ in mismatch)
        for k, v in c2.most_common(10):
            print('    %-18r %d 条' % (k, v))

    print('')
    print('=' * 88)
    if mismatch:
        print('⇒ **规格生成器有模型归属错误**：%d 条（%.1f%%）'
              % (len(mismatch), 100 * len(mismatch) / max(1, len(specs))))
        print('   ⇒ 这些条目在校验时去查错误模型的装扮表 ⇒ 必然 FAIL')
        print('   ⇒ **不是产品缺陷，是规格 BUG**')
    else:
        print('⇒ ✅ 全部匹配')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())