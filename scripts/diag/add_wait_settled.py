# S395 add cdp_wait.wait_settled shared helper (used by step 9 and step 15)
# NOTE: no triple-quotes anywhere inside this file
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
CW = ROOT + r'\scripts\diag\cdp_wait.py'

HELPER = [

    "",
    "# ----------------------------------------------------------------------------",
    "# S395 (2026-11-07) wait_settled: wait until a parameter value is STABLE",
    "#",
    "# Why this exists (auditor finding, both probes failed the same way):",
    "#   vendor sets state.currentGroup to the idle group in the SAME frame that the",
    "#   curve is still interpolating its last frame. So \"cur == idle\" does NOT mean",
    "#   \"playback finished\" - a single snap() right after sees a TRANSITION value",
    "#   (observed: v=4.2167, which is a mid-point of the 0->4->8->12 curve).",
    "#",
    "# Two traps this helper avoids:",
    "#   1) Two consecutive samples taken <1 frame apart land on the SAME frame,",
    "#      so abs-diff is always 0 => FALSE stability. Must sleep >=100ms.",
    "#   2) A value that merely equals the expected number may have been written by",
    "#      another channel (e.g. the curve's final value). Requires an independent",
    "#      proof that the pin path really ran => caller passes cw_key and we also",
    "#      report the constWins delta.",
    "#",
    "# Returns dict: {ok, v, cur, prio, cw, cw_delta, waited_s, samples}",
    "#   ok = cur in idle-ish group AND prio<=1 AND value stable (3 identical) AND",
    "#        cw_delta > 0 when cw_key given",
    "# ----------------------------------------------------------------------------",
    "def wait_settled(ev, read_expr, max_s=20.0, settle_n=3, step_s=0.15,",
    "                 idle_vs=None, need_cw=False):",
    '    """Wait for a stable parameter reading. See block comment above."""',
    "    import time as _t",
    "    t0 = _t.time()",
    "    prev = None",
    "    same = 0",
    "    cw0 = None",
    "    last = {}",
    "    samples = 0",
    "    while _t.time() - t0 < max_s:",
    "        r = ev(read_expr, 25)",
    "        samples += 1",
    "        d = {}",
    "        if isinstance(r, str) and r.startswith('{'):",
    "            try:",
    "                import json as _j",
    "                d = _j.loads(r)",
    "            except Exception:",
    "                d = {}",
    "        last = d",
    "        if cw0 is None:",
    "            cw0 = d.get('cw')",
    "        cur = str(d.get('cur') or '')",
    "        v = d.get('v')",
    "        prio = d.get('prio')",
    "        in_idle = bool(cur) and (idle_vs is None or cur not in idle_vs)",
    "        in_idle = in_idle and ('idle' in cur or 'main' in cur or 'home' in cur)",
    "        if in_idle and (prio or 0) <= 1 and v is not None:",
    "            if prev is not None and abs(v - prev) < 0.01:",
    "                same += 1",
    "                if same >= (settle_n - 1):",
    "                    cw_delta = (d.get('cw') or 0) - (cw0 or 0)",
    "                    ok = (cw_delta > 0) if need_cw else True",
    "                    return {'ok': ok, 'v': v, 'cur': cur, 'prio': prio,",
    "                            'cw': d.get('cw'), 'cw_delta': cw_delta,",
    "                            'waited_s': round(_t.time() - t0, 2), 'samples': samples}",
    "            else:",
    "                same = 0",
    "            prev = v",
    "        _t.sleep(step_s)",
    "    cw_delta = (last.get('cw') or 0) - (cw0 or 0)",
    "    return {'ok': False, 'v': last.get('v'), 'cur': last.get('cur'),",
    "            'prio': last.get('prio'), 'cw': last.get('cw'), 'cw_delta': cw_delta,",
    "            'waited_s': round(_t.time() - t0, 2), 'samples': samples, 'timeout': True}",
    "",
]

TRIPLE = chr(34) * 3


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(CW)
    text = io.open(CW, encoding='utf-8', newline='').read()
    if 'def wait_settled' in text:
        print('already present')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 插在文件末尾（在 __main__ 之前如果有的话，否则直接末尾）
    ins_at = len(lines)
    for i, l in enumerate(lines):
        if l.startswith('if __name__'):
            ins_at = i
            break
    lines[ins_at:ins_at] = HELPER

    out = nl.join(lines)
    if md5(CW) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(CW, 'w', encoding='utf-8', newline='').write(out)
    print('OK appended wait_settled to cdp_wait.py  md5 %s -> %s' % (before, md5(CW)))
    return 0


if __name__ == '__main__':
    sys.exit(main())