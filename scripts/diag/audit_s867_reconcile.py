#!/usr/bin/env python3
"""审核一次性核验（S867 最终对账）：把我的离线预期按**归一化后的 spec 键**重算，
   验证 S867 的 15/0/29/36 是否完全正确。

上一版预期用的是未归一的旧 spec（2 个模型键大小写不符）⇒ NO_TABLE→ERROR 5 条。
S866 归一后那 5 条变成真正可判 ⇒ 预期应更新。
只读。
"""
import collections
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

NAT = json.load(open(os.path.join(ROOT, 'Output/gallery_v2/curve_nature.json'), encoding='utf-8'))['models']
CUR = json.load(open(os.path.join(ROOT, 'Output/gallery_v2/motion_curve_sets.json'), encoding='utf-8'))
spec = json.load(open(os.path.join(ROOT, '.diag', 'spec_was_ku80.json'), encoding='utf-8'))['specs']
run = json.load(open(os.path.join(ROOT, '.diag', 's867_ku80.json'), encoding='utf-8'))['results']


def nature_of(model, group, pid):
    gg = (NAT.get(model) or {}).get(group)
    if gg is None:
        cs = (CUR.get(model) or {}).get(group)
        if cs is None:
            return 'NO_TABLE'
        return 'NO_CURVE' if pid not in set(cs) else 'NO_TABLE'
    if pid not in gg:
        cs = (CUR.get(model) or {}).get(group)
        if cs is None:
            return 'NO_TABLE'
        return 'NO_CURVE' if pid not in set(cs) else 'NO_TABLE'
    return gg[pid]


print('%-4s %-16s %-20s %-14s %-13s %-14s %-10s %s'
      % ('#', 'spec', 'model', 'param', 'trigger', 'nature', '预期', '实测'))
print('-' * 132)
b = collections.Counter()
mismatch = 0
for i, (sp, r) in enumerate(zip(spec, run), 1):
    e = sp.get('expect') or {}
    pid = e.get('param') or (sp.get('input') or {}).get('param')
    trig = (sp.get('input') or {}).get('trigger_group')
    n = nature_of(sp['model'], trig, pid)
    exp_v = 'NO_DISCRIMINATION' if n == 'anim' else ('ERROR' if n == 'NO_TABLE' else 'JUDGED')
    got = r['verdict']
    got_v = got if got in ('NO_DISCRIMINATION', 'ERROR') else 'JUDGED'
    b[(exp_v, got_v)] += 1
    if exp_v != got_v:
        mismatch += 1
        print('%-4d %-16s %-20s %-14s %-13s %-14s %-10s %s  ✗'
              % (i, r['id'], sp['model'], pid, trig, n, exp_v, got))
print()
print('预期 vs 实测 交叉表：')
for k, v in sorted(b.items()):
    flag = '' if k[0] == k[1] else '   ✗'
    print('   预期 %-20s 实测 %-20s %3d%s' % (k[0], k[1], v, flag))
print()
print('分类不一致：%d / %d 条' % (mismatch, len(spec)))
print()
jc = collections.Counter(r['verdict'] for r in run)
print('实测判决分布：', dict(jc), '合计', sum(jc.values()))
