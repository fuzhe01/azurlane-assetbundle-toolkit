"""全库统计「无行为区」的分布，区分「真源本来就没配」与「我们漏实现」。

## 为什么要做
用户反馈「判定区点击无反应」。要区分两类，不能用个案推：
  A 真源本来就没配行为（action/param/relation 全无，且 type 也没有）⇒ 点不动是对的
  B 真源有行为但我们没实现 ⇒ 真缺陷

## 判据（严格按真源字段，不猜）
对 ship_l2d.json 的每一行：
  has_action   : action_trigger.action 或 action_list 非空
  has_param    : parameter 非空且 != 'empty'
  has_relation : relation_parameter 非空
  has_type     : action_trigger.type 非空
  ⇒ 四者全无 = A 类（死区）
  ⇒ has_type 但无 action/param/relation = **需人工看**（type 有了但没载体）
"""
import io
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')


def nz(v):
    if v is None:
        return False
    if isinstance(v, str):
        s = v.strip()
        return bool(s) and s not in ('empty', '0', '{}', '[]')
    if isinstance(v, (list, dict)):
        return bool(v)
    return True


def main():
    j = json.load(io.open(RAW, encoding='utf-8'))
    rows = [v for v in j.values() if isinstance(v, dict)]
    print('ship_l2d 总行 %d' % len(rows))

    cls = Counter()
    per_skin_dead = defaultdict(list)
    type_only = []

    for r in rows:
        at = r.get('action_trigger')
        at = at if isinstance(at, dict) else {}
        has_action = nz(at.get('action')) or nz(at.get('action_list'))
        has_param = nz(r.get('parameter')) and str(r.get('parameter')).strip() != 'empty'
        has_rel = nz(r.get('relation_parameter'))
        has_type = nz(at.get('type'))
        oc = nz(r.get('offset_circle'))
        ox = nz(r.get('offset_x')) or nz(r.get('offset_y'))

        if has_action:
            cls['A1 有 action/action_list'] += 1
        elif has_rel:
            cls['A2 有 relation_parameter'] += 1
        elif has_param and (ox or oc):
            cls['A3 有 param + offset（拖动型）'] += 1
        elif has_param:
            cls['A4 有 param（无 offset）'] += 1
        elif oc:
            cls['A5 只有 offset_circle'] += 1
        elif has_type:
            cls['B1 有 type 但无 action/param/relation'] += 1
            type_only.append((r.get('ship_skin_id'), r.get('draw_able_name'), at.get('type'),
                              json.dumps(at, ensure_ascii=False)[:80]))
        else:
            cls['C 全无（真·死区）'] += 1
            per_skin_dead[r.get('ship_skin_id')].append(r.get('draw_able_name'))

    print()
    print('=== 全库分布 ===')
    for k in sorted(cls):
        print('  %-40s %6d' % (k, cls[k]))

    print()
    print('=== B1 明细（有 type 但无载体，共 %d 行）===' % len(type_only))
    tc = Counter(t[2] for t in type_only)
    print('  按 type：%s' % dict(tc))
    for t in type_only[:25]:
        print('  skin=%-8s draw=%-14s type=%-3s at=%s' % t)
    if len(type_only) > 25:
        print('  ...共 %d 行' % len(type_only))

    print()
    print('=== C 类（真·死区）涉及 %d 个皮肤 ===' % len(per_skin_dead))
    top = sorted(per_skin_dead.items(), key=lambda kv: -len(kv[1]))[:12]
    for sid, draws in top:
        print('  skin=%-8s %2d 个死区：%s' % (sid, len(draws), ','.join(draws[:10])))

    out = os.path.join(ROOT, '.diag', 'dead_areas.json')
    json.dump({'counts': dict(cls),
               'type_only': type_only,
               'dead_by_skin': {str(k): v for k, v in per_skin_dead.items()}},
              io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print()
    print('→ %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
