#!/usr/bin/env python3
"""§354b 逐模型对齐审计（审核给的**伪造不了**的判据）。

## 为什么用逐模型对齐，不看"模型数"
```
审核两轮给出相反的数字（86 → 9），说明「模型数/覆盖率」这个指标**容易被串味伪造**
逐模型条数对齐**伪造不了**：
  串味会让某些模型条数虚高（如 baifeng_2 从 2 → 20）
  阉割会让某些模型条数归零（如 yuekechengii_3 从 2 → 0）
⇒ 只有「每个模型的条数都精确对上」才算对
```

## 期望（审核最终确认，9 模型 / 56 条）
```
aersasi_3                  = 2
baifeng_2                  = 2
guandao_3                  = 1
jinshi_2                   = 2
ougen_8                    = 4
qianjian_2                 = 3
suweiaitongmeng_3          = 38
yuekechengii_3             = 2
zengkehaijunshangjiang_2   = 2
合计 56
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
G = os.path.join(ROOT, 'Output', 'gallery_v2')

EXPECT = {
    'aersasi_3': 2,
    'baifeng_2': 2,
    'guandao_3': 1,
    'jinshi_2': 2,
    'ougen_8': 4,
    'qianjian_2': 3,
    'suweiaitongmeng_3': 38,
    'yuekechengii_3': 2,
    'zengkehaijunshangjiang_2': 2,
}


def main():
    mc = json.load(open(os.path.join(G, 'motion_chain.json'), encoding='utf-8'))
    mp = json.load(open(os.path.join(G, 'moc3_params.json'), encoding='utf-8'))
    models = mc.get('models') or {}

    # 统计：以「state_sets 里的**参数条目总数**」为准（审核的 4 条/2 条是这个口径）
    got = {}
    for m, o in models.items():
        ss = o.get('state_sets') or {}
        n = sum(len(v or {}) for v in ss.values())
        if n:
            got[m] = n
    total = sum(got.values())

    print(f'有 state_sets 的模型：{len(got)} 个，参数条目合计 {total} 条')
    print()
    print('=== 逐模型对齐（★ 伪造不了的判据）===')
    ok = True
    allm = sorted(set(EXPECT) | set(got))
    for m in allm:
        want = EXPECT.get(m)
        have = got.get(m, 0)
        if want is None:
            mark = '⚠️ 多出'
            ok = False
        elif have == want:
            mark = '✅'
        elif have == 0:
            mark = '❌ 缺（被阉割）'
            ok = False
        else:
            mark = f'❌ 差 {have-want:+d}'
            ok = False
        print(f'  {mark:16s} {m:28s} got={have:3d} want={want if want is not None else "-"}')

    # 外来参数（第 3 层闸的验证）
    bad = []
    for m, o in models.items():
        own = set(mp.get(m) or [])
        for g, v in (o.get('state_sets') or {}).items():
            for p in (v or {}):
                if p not in own:
                    bad.append((m, g, p))
    print(f'\n外来参数：{len(bad)} 条（期望 0）')
    for x in bad[:6]:
        print(f'  ✗ {x}')

    # qianjian_2 的 Water4 应被**参数级**跳过，Water1/2/3 必须保住
    q = (models.get('qianjian_2') or {}).get('state_sets') or {}
    qp = [p for v in q.values() for p in (v or {})]
    print(f'\nqianjian_2 保留的参数：{sorted(set(qp))}')
    water_ok = ('Water4' not in qp) and any(p.startswith('Water') for p in qp)
    print(f'  {"✅" if water_ok else "❌"} Water4 被跳过且 Water1/2/3 保住（参数级 skip 生效）')
    ok = ok and water_ok

    print('\n' + ('✅ 逐模型对齐通过' if (ok and not bad) else '❌ 未通过'))
    return 0 if (ok and not bad) else 1


if __name__ == '__main__':
    sys.exit(main())