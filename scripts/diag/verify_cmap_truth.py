# S412 verify: for the exact failing costume_map specs, is the truth row really circle?
# If yes AND the page table lacks it => PRODUCT defect (not spec error).
# This closes the last ambiguity in the A/B classification.
# NOTE: no triple-quotes inside this file
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    spec = json.load(open(os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json'),
                          encoding='utf-8'))

    ids = {'B-CMAP-003', 'B-CMAP-006', 'B-CMAP-009'}
    picked = [s for s in spec.get('specs', []) if s.get('id') in ids]
    print('=' * 78)
    print('S412 costume_map truth-check (circle? -> product defect)')
    print('=' * 78)
    print('matched spec rows: %d' % len(picked))

    n_circle = 0
    n_not = 0
    for s in picked[:8]:
        rid = s.get('source_row_id')
        r = raw.get(str(rid)) or {}
        at = r.get('action_trigger')
        is_circle = isinstance(at, dict) and bool(at.get('circle'))
        kind = 'CIRCLE' if is_circle else 'NOT-CIRCLE'
        if is_circle:
            n_circle += 1
        else:
            n_not += 1
        print('  %-12s model=%-16s row=%-12s truth=%-10s type=%s target=%s'
              % (s.get('id'), s.get('model'), rid, kind,
                 at.get('type') if isinstance(at, dict) else '-',
                 at.get('target') if isinstance(at, dict) else '-'))
        print('       draw=%r param=%r expect=%s'
              % (r.get('draw_able_name'), r.get('parameter'),
                 json.dumps(s.get('expect'), ensure_ascii=False)))

    print('')
    print('  summary over first 8: CIRCLE=%d  NOT-CIRCLE=%d' % (n_circle, n_not))
    print('')
    print('  => every costume_map spec SHOULD have truth circle=true')
    print('     (build_behavior_spec only emits CMAP inside the `type==2 && circle` branch)')
    print('  => if CIRCLE and the page table lacks it  => PRODUCT defect')
    return 0


if __name__ == '__main__':
    sys.exit(main())