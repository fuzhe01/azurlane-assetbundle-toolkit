#!/usr/bin/env python3
"""S854 把 spec 的模型键归一化到 map 的键空间（审核报告 2 C2 根因）。

## 缺陷（审核实测 + 我复核）
```
spec 的 model 键有 3 个大小写与 map 不一致：
  lafeiII_3         → map 里是 lafeiii_3
  liekexingdunII_2  → map 里是 liekexingdunii_2
  yuekechengII_3    → map 里是 yuekechengii_3

⇒ 前端 `KEY2ROWS_CACHE[sk.key]` 用 URL 里的 ?ship= 原样键查表 ⇒ 查不到
⇒ `__l2Rows()` 返回空 ⇒ wait_model 判"模型未就绪" ⇒ 5 条 spec 判 ERROR
⇒ 但这**不是产品缺陷**，是 spec 键空间与 map 不同源
```

## 影响面（实测）
```
3 个键 / 共 **99 条 spec** 受影响（不是只有 5 条 ERROR —— 那 5 条只是碰巧先撞上）
```

## 修法（零浏览器成本）
```
① 建 spec.model → map.model 的映射：先原样匹配，失败则 key.lower() 匹配
② 只改能唯一匹配上的；匹配不上或一对多的 ⇒ **不动**，落报告
③ 写盘前自检：改后每个 model 都必须在 map 里存在
```

## 判据
```
· 改后 `set(spec.model) - set(map.keys())` 必须为空
· 改动条数 == 预期；未改动的（无法匹配）必须逐个打印
· 原文件先备份
```

用法：py -3 scripts/diag/normalize_spec_model_keys.py [--apply]
"""
import json
import os
import shutil
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

SPEC = os.path.join(_ROOT, 'docs', 'spec', 'behavior_spec_multi.json')
MAP = os.path.join(_ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')


def main():
    apply_ = '--apply' in sys.argv
    # S860 支持 --in 指定任意 spec 文件（默认只处理 multi）
    # ## 为什么需要（审核报告 7 指出）
    # ```
    # S854 只改了 docs/spec/behavior_spec_multi.json
    # 而 .diag/spec_was_ku80.json 与 spec_unimpl80.json **仍是旧键**
    # ⇒ 那 5 条（liekexingdunII_2 / yuekechengII_3）在新判据下返回 NO_TABLE ⇒ 判 ERROR
    # ⇒ 但它们是**可修的数据缺陷**，不是结构性不可判 ⇒ 必须一并归一
    # ```
    global SPEC
    for idx, a in enumerate(sys.argv):
        if a == '--in' and idx + 1 < len(sys.argv):
            SPEC = sys.argv[idx + 1]
    spec_doc = json.load(open(SPEC, encoding='utf-8'))
    specs = spec_doc['specs']
    m = json.load(open(MAP, encoding='utf-8'))

    exact = set(m)
    low = {}
    for k in m:
        low.setdefault(k.lower(), []).append(k)

    # 建映射
    mapping = {}
    unresolved = []
    ambiguous = []
    for sm in sorted(set(str(s.get('model') or '') for s in specs)):
        if sm in exact:
            continue
        cand = low.get(sm.lower()) or []
        if len(cand) == 1:
            mapping[sm] = cand[0]
        elif len(cand) == 0:
            unresolved.append(sm)
        else:
            ambiguous.append((sm, cand))

    print('=' * 84)
    print('模型键归一化')
    print('=' * 84)
    print('spec 模型键 %d / map 模型键 %d'
          % (len(set(str(s.get("model") or "") for s in specs)), len(exact)))
    print('\n需归一化 %d 个:' % len(mapping))
    for a, b in mapping.items():
        print('  %-20s → %s' % (a, b))
    if unresolved:
        print('\n无法匹配 %d 个（不动）:' % len(unresolved))
        for x in unresolved:
            print('  %s' % x)
    if ambiguous:
        print('\n一对多 %d 个（不动）:' % len(ambiguous))
        for x, c in ambiguous:
            print('  %-20s → %s' % (x, c))

    n_hit = sum(1 for s in specs if str(s.get('model') or '') in mapping)
    print('\n受影响 spec: %d 条' % n_hit)

    if not apply_:
        print('\n（dry-run，未写盘；加 --apply 生效）')
        return 0

    if not mapping:
        print('\n无需改动')
        return 0

    bak = SPEC + '.bak_s854'
    shutil.copy2(SPEC, bak)
    print('\n备份: %s' % os.path.basename(bak))

    for s in specs:
        mo = str(s.get('model') or '')
        if mo in mapping:
            s['model'] = mapping[mo]
        # uid 里也含模型名，一起改（否则 uid 与 model 不一致，会破坏唯一性检查）
        if s.get('uid'):
            old_uid = s['uid']
            # uid 形如 "<id>@<model>"，只替换 @ 后面的模型部分
            if '@' in old_uid:
                head, _, tail = old_uid.rpartition('@')
                if tail in mapping:
                    s['uid'] = head + '@' + mapping[tail]

    # 写盘前自检
    left = set(str(s.get('model') or '') for s in specs) - exact
    print('自检: 归一化后仍有 %d 个模型不在 map 里 %s' % (len(left), sorted(left)[:5]))
    if left:
        print('✗ 自检不过，不写盘')
        return 3

    json.dump(spec_doc, open(SPEC, 'w', encoding='utf-8'), ensure_ascii=False)
    print('已写盘: %s' % SPEC)

    # 回读校验
    chk = json.load(open(SPEC, encoding='utf-8'))
    models = set(str(s.get('model') or '') for s in chk['specs'])
    ok = not (models - exact)
    uids = [s.get('uid') for s in chk['specs'] if s.get('uid')]
    print('回读: %d 条 / %d 模型 / 全部在 map 里=%s / uid 唯一=%s'
          % (len(chk['specs']), len(models), ok, len(set(uids)) == len(uids)))
    return 0 if ok else 3


if __name__ == '__main__':
    sys.exit(main())
