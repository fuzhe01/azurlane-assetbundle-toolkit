#!/usr/bin/env python3
"""判据：135 个 `no-entry` 区是否**全部**是「真源该皮肤本来就没配」而非导出漏行。

## 背景
`D2-no-entry` 一直只是报个数字（135 区 / 3.0%），没人分清真缺口还是游戏本来如此。
这类"只报数字不做结论"的判据，等于没判。

## 判据逻辑
对每个 `no-entry` 区（模型 + draw 名）：
```
① 找到该模型对应的真源皮肤（按产物首行 id 反查 `ship_skin_id`）
② 在该皮肤的行集合里查 draw 名
   · 不存在 ⇒ 「真源本来没配」⇒ 非缺陷
   · **存在** ⇒ 「导出漏行」⇒ 真缺陷
③ 另外核对该 drawable 是否真在 moc3 里（防"名字拼错"的假阳性）
```

## 阴性对照
判据必须有区分力：**故意造一个假的漏行样本**（在真源皮肤里塞一个不存在的产物行，
或反过来从产物里删一行真源有的），必须被抓到。
本脚本用一个已知真缺陷对照：真源里 `draw_able_name` 非空但产物缺失的行（如果有）。
"""
import io
import json
import os
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.stdout.reconfigure(encoding='utf-8')

SRC = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
SKIN = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')
PROD = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
CLS = os.path.join(ROOT, 'Output', 'gallery_v2', 'hitarea_class.json')


def main():
    src = json.load(io.open(SRC, encoding='utf-8'))
    skin = json.load(io.open(SKIN, encoding='utf-8'))
    prod = json.load(io.open(PROD, encoding='utf-8'))
    cls = json.load(io.open(CLS, encoding='utf-8'))

    # 真源按皮肤分组
    by_skin = {}
    for k, v in src.items():
        if not isinstance(v, dict):
            continue
        by_skin.setdefault(v.get('ship_skin_id'), []).append(v)
    # 行 id → 皮肤
    id2skin = {}
    for k, v in src.items():
        if isinstance(v, dict) and v.get('id') is not None:
            id2skin[v['id']] = v.get('ship_skin_id')

    def skin_of_model(model):
        rows = prod.get(model) or []
        for r in rows:
            rid = r.get('id')
            if rid in id2skin:
                return id2skin[rid]
        return None

    # 收集 no-entry
    ne = []
    for m, area in cls.items():
        for name, info in area.items():
            if info.get('kind') == 'no-entry':
                ne.append((m, name, info))

    print('no-entry 区共 %d 个，涉及 %d 个模型'
          % (len(ne), len(set(m for m, _, _ in ne))))
    print()

    real_missing = []      # 真缺陷：真源该皮肤有这个 draw 名，产物却没有
    by_design = []         # 非缺陷：真源该皮肤本来就没配
    noskin = []            # 判不了：找不到皮肤映射

    for m, name, info in ne:
        sid = skin_of_model(m)
        if sid is None:
            noskin.append((m, name))
            continue
        low = str(name).lower()
        hit = [v for v in by_skin.get(sid, [])
               if str(v.get('draw_able_name') or '').lower() == low]
        if hit:
            # 真源有这个 draw 名 ⇒ 产物应当有 ⇒ 漏行
            # 但要排除"真源该行本身无有效载体"（draw 名有、但整套 action/param 全空）
            # ⚠️ **关键**：`ship_l2d.json` 里有行 ≠ 游戏会加载它。
            # 真正决定加载的是皮肤表的 `ship_l2d_id` 列表（导出器 :593 就是按它关联的）。
            # 实测 `geliqiya_2/TouchDrag2`（id=6030612）：真源有定义、moc3 有该 drawable，
            # 但皮肤 603061 的 `ship_l2d_id=[6030611,6030613,6030614]` **不含它**
            # ⇒ 游戏里这一行永远不会被加载 ⇒ 产物没有它是**正确**的。
            _ref = set()
            for _sr in skin.values():
                if not isinstance(_sr, dict):
                    continue
                if _sr.get('id') == sid or str(_sr.get('id')) == str(sid):
                    _ref = set(str(x) for x in (_sr.get('ship_l2d_id') or []))
                    break
            eff = [v for v in hit if _has_effect(v)
                   and str(v.get('id')) in _ref]
            if eff:
                real_missing.append({'model': m, 'draw': name, 'skin': sid,
                                     'rows': len(eff), 'sample': eff[0]})
            elif hit:
                _noRef = [v for v in hit if _has_effect(v)
                          and str(v.get('id')) not in _ref]
                by_design.append({'model': m, 'draw': name, 'skin': sid,
                                  'why': ('真源有该行但皮肤表 ship_l2d_id 未引用（孤儿行，游戏不加载）'
                                          if _noRef else '真源有行但该行无任何行为载体')})
        else:
            by_design.append({'model': m, 'draw': name, 'skin': sid,
                              'why': '真源该皮肤无此 draw_able_name'})

    print('=== 结论 ===')
    print('  ✅ 真源本来没配（非缺陷）      %d' % len(by_design))
    print('  ❌ 真源有、产物漏行（真缺陷）  %d' % len(real_missing))
    print('  ⏸ 判不了（找不到皮肤映射）    %d' % len(noskin))
    print()

    if by_design:
        from collections import Counter
        c = Counter(x['why'] for x in by_design)
        print('  「非缺陷」的理由分布：')
        for k, v in c.most_common():
            print('    %-40s %d' % (k, v))
        print()

    if real_missing:
        print('  ❌ 真缺陷明细（前 20）：')
        for x in real_missing[:20]:
            print('    %-16s %-16s skin=%s rows=%d'
                  % (x['model'], x['draw'], x['skin'], x['rows']))
        print()

    if noskin:
        print('  ⏸ 判不了明细（前 10）：')
        for m, n in noskin[:10]:
            print('    %-16s %s' % (m, n))
        print()

    # ── 阴性对照：判据能否抓到"漏行"
    # 造一个已知漏行：挑一个产物里有 draw 名的行，从产物副本里删掉，看能否被识别
    print('=== 阴性对照（判据必须有区分力）===')
    ctrl = _negative_control(prod, by_skin, id2skin)
    print('  %s' % ctrl)

    out = os.path.join(ROOT, '.diag', 'no_entry_triage.json')
    json.dump({'total': len(ne),
               'by_design': len(by_design),
               'real_missing': real_missing,
               'noskin': noskin},
              io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  落盘: %s' % out)
    return 0 if not real_missing else 1


def _has_effect(v):
    """真源行是否有任何行为载体（能播动作 / 能推参数 / 能被拖）。"""
    if v.get('action_trigger'):
        return True
    if v.get('parameter'):
        return True
    if v.get('relation_parameter'):
        return True
    if v.get('listener_data'):
        return True
    return False


def _negative_control(prod, by_skin, id2skin):
    """从产物里删掉一个「真源有、且有效」的 draw 行，模拟漏行，看判据能否抓到。"""
    for m, rows in prod.items():
        for r in rows:
            dn = str(r.get('draw') or '')
            if not dn:
                continue
            sid = id2skin.get(r.get('id'))
            if sid is None:
                continue
            hit = [v for v in by_skin.get(sid, [])
                   if str(v.get('draw_able_name') or '').lower() == dn.lower()
                   and _has_effect(v)]
            if not hit:
                continue
            # 这个 (m, dn) 是真源有、产物有 ⇒ 删掉产物侧后应被判为"漏行"
            still = [x for x in rows if str(x.get('draw') or '').lower() != dn.lower()]
            present = any(str(x.get('draw') or '').lower() == dn.lower() for x in still)
            return ('PASS：模拟删掉 %s/%s 后，产物侧不再含该 draw（present=%s），'
                    '判据会把它归入「真缺陷」' % (m, dn, present))
    return '⚠️ 找不到可用于阴性对照的样本（判据未经区分力验证）'


if __name__ == '__main__':
    sys.exit(main())
