# S419 verify why costume_params.json lacks touch_drag7 for aerbien_3.
# Candidate gate: l2d_costume_export.py L45 `if len(set(vals)) < 2: continue`
# (a parameter that never takes 2+ distinct values across idle groups is skipped).
# Also possible: EXCLUDE_REGEX_HINTS (L42) or kind not in (switch, slider) (L39).
# NOTE: no triple-quotes inside this file
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
EXP = os.path.join(ROOT, 'scripts', 'diag', 'l2d_costume_export.py')


def main():
    src = io.open(EXP, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')
    print('=' * 76)
    print('S419 l2d_costume_export gates (aerbien_3 / touch_drag7)')
    print('=' * 76)
    for i, l in enumerate(lines[30:60], start=31):
        print('  L%d: %s' % (i, l[:100]))

    print('')
    print('--- truth row for the failing spec (20607207) ---')
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    r = raw.get('20607207')
    if r:
        print('  draw=%r param=%r start=%r range=%r mode=%r' 
              % (r.get('draw_able_name'), r.get('parameter'),
                 r.get('start_value'), r.get('range'), r.get('mode')))
        print('  action_trigger=%s' % json.dumps(r.get('action_trigger'), ensure_ascii=False))

    print('')
    print('--- what the export table actually has for aerbien_3 ---')
    cp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json'),
                       encoding='utf-8'))
    d = cp.get('aerbien_3') or []
    ids = [str(it.get('id')) for it in d]
    print('  %d items; has touch_drag7 = %s' % (len(ids), 'touch_drag7' in ids))
    print('  ids: %s' % ids)

    print('')
    print('--- how many distinct values does touch_drag7 take across aerbien_3 motions? ---')
    mc = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json'),
                       encoding='utf-8'))
    m = (mc.get('models') or {}).get('aerbien_3') or {}
    # state_sets / state_set_by_group 里查
    ss = m.get('state_sets') or {}
    sbg = m.get('state_set_by_group') or {}
    hit_ss = ss.get('touch_drag7') if isinstance(ss, dict) else None
    print('  state_sets[touch_drag7] = %r' % (hit_ss,))
    if isinstance(sbg, dict):
        rows = [(k, v.get('touch_drag7')) for k, v in sbg.items()
                if isinstance(v, dict) and 'touch_drag7' in v]
        print('  state_set_by_group rows mentioning touch_drag7: %s' % (rows[:8],))

    print('')
    print('--- motion curves: distinct values of touch_drag7 in aerbien_3 ---')
    cs = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'curve_nature.json'),
                        encoding='utf-8'))
    nat = ((cs.get('models') or {}).get('aerbien_3') or {})
    kinds = {}
    for g, params in nat.items():
        if isinstance(params, dict) and 'touch_drag7' in params:
            kinds[g] = params['touch_drag7']
    print('  curve_nature entries: %d  sample: %s'
          % (len(kinds), list(kinds.items())[:6]))
    print('  => "const" everywhere means the parameter never animates => len(set(vals)) may be 1')
    return 0


if __name__ == '__main__':
    sys.exit(main())