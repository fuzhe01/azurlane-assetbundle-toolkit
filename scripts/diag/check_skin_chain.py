#!/usr/bin/env python3
"""S548 查 sid/row_ids 与实际真源行的对应关系（归属错误的根因）。

## 已知
```
spec.model='ankeleiqi_3'，source_row_id=19903222
但真源 19903222 的 ship_skin_id=199041 ⇒ painting='qiershazhi_2'
⇒ 说明生成该 spec 时，model='ankeleiqi_3' 却取到了 qiershazhi_2 的行
```

## 待查
```
① ankelejqi_3 的 skin_chain 返回的 sid 是什么
② 该 sid 的 ship_l2d_id 列表里有没有 19903222
③ 若没有 ⇒ row_ids 从哪来（是否用了**全局的行列表**而不是按 sid 过滤）
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
AZ = os.path.join(ROOT, 'inputs', 'azdata')


def main():
    raw = json.load(open(os.path.join(AZ, 'ship_l2d.json'), encoding='utf-8'))
    tpl = json.load(open(os.path.join(AZ, 'ship_skin_template.json'),
                         encoding='utf-8'))

    print('=' * 88)
    print('S548 skin_chain 与 row_ids 的对应')
    print('=' * 88)

    for model in ('ankeleiqi_3', 'qiershazhi_2', 'aersasi_2', 'kewei_4'):
        print('\n--- %s ---' % model)
        exact = folded = None
        for sid, v in tpl.items():
            if not isinstance(v, dict):
                continue
            pf = str(v.get('prefab') or '')
            if not pf:
                continue
            ids = v.get('ship_l2d_id')
            if not (isinstance(ids, list) and ids):
                continue
            if pf == model:
                exact = (sid, [str(x) for x in ids], v)
                break
            if folded is None and pf.lower() == model.lower():
                folded = (sid, [str(x) for x in ids], v)
        hit = exact or folded
        if not hit:
            print('  skin_chain: **无匹配**')
            continue
        sid, ids, v = hit
        print('  sid=%r prefab=%r' % (sid, v.get('prefab')))
        print('  ship_l2d_id 前 10: %s  (共 %d)' % (ids[:10], len(ids)))
        # 检查 19903222 是否在 ids 里
        for probe in ('19903222', '19903230'):
            print('    %s 在该 sid 的 ids 里: %s' % (probe, probe in ids))
            row = raw.get(probe)
            if row:
                print('      真源该行 ship_skin_id=%r' % row.get('ship_skin_id'))

    # 关键：19903222 属于哪个 sid
    print('')
    print('=== 19903222 / 19903230 的真源归属 ===')
    for probe in ('19903222', '19903230', '80503110'):
        row = raw.get(probe)
        if not row:
            continue
        sid = row.get('ship_skin_id')
        t = tpl.get(str(sid)) or {}
        print('  row=%s sid=%r prefab=%r' % (probe, sid, t.get('prefab')))

    print('')
    print('=' * 88)
    print('⇒ 若 ankelejqi_3 的 sid 的 ship_l2d_id **不含** 19903222，')
    print('   而 spec 却引用了它 ⇒ row_ids 来源不是该 sid ⇒ **必须查取行逻辑**')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())