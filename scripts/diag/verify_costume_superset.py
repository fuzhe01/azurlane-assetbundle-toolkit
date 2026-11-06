# S422 verify the regenerated costume table is a SUPERSET of the old one (no lost items).
# Discipline: a pipeline change must never silently drop existing coverage.
# Compare {model: {id...}} of the backup vs the new file.
# NOTE: no triple-quotes inside this file
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NEW = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json')
OLD = os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json.bak-s452')


def norm(d):
    out = {}
    for m, rows in (d or {}).items():
        out[m] = {str(it.get('id')) for it in (rows or []) if it.get('id')}
    return out


def main():
    for p in (NEW, OLD):
        if not os.path.isfile(p):
            print('FAIL: missing %s' % p)
            return 2
    new = norm(json.load(open(NEW, encoding='utf-8')))
    old = norm(json.load(open(OLD, encoding='utf-8')))

    n_new = sum(len(v) for v in new.values())
    n_old = sum(len(v) for v in old.values())
    print('=' * 76)
    print('S422 costume table regression check (must be SUPERSET)')
    print('=' * 76)
    print('  old: %d models / %d params' % (len(old), n_old))
    print('  new: %d models / %d params' % (len(new), n_new))

    lost_models = [m for m in old if m not in new]
    lost_items = []
    for m, ids in old.items():
        if m not in new:
            continue
        miss = ids - new[m]
        for pid in sorted(miss):
            lost_items.append((m, pid))
    gained = 0
    for m, ids in new.items():
        gained += len(ids - old.get(m, set()))

    print('')
    if lost_models:
        print('  ❌ LOST MODELS (%d): %s' % (len(lost_models), lost_models[:8]))
    if lost_items:
        print('  ❌ LOST ITEMS (%d): %s' % (len(lost_items), lost_items[:10]))
    if not lost_models and not lost_items:
        print('  ✅ no model and no item was lost (new ⊇ old)')
    print('  gained items: %d' % gained)

    # 关键抽查：本轮的根因参数必须出现
    key = 'touch_drag7'
    print('')
    print('  spot check: aerbien_3 / %s present = %s'
          % (key, key in new.get('aerbien_3', set())))
    return 0 if (not lost_models and not lost_items) else 1


if __name__ == '__main__':
    sys.exit(main())