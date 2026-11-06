# S409 eval: navigate to the spec's own model before evaluating it.
# ROOT CAUSE (verified): DEFAULT_URL is '?ship=ougen_8' but the multi-model spec file
# contains specs for 137 different models. eval had no model switch, so specs belonging
# to `adaerbote_3` were executed on the `ougen_8` page.
# Decisive evidence: on aderbote_3 itself (independent probe) TouchIdle3 correctly maps
# to touch_idle3 (am.action='touch_idle3', after='touch_idle3', select value same).
# On ougen_8, TouchIdle3 maps to touch_idle4 => the mismatch was页 mismatch, not a defect.
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'

NAV_HELPER = [
    "",
    "def nav_to_model(ob, base_url, model, budget=90.0):",
    '    """S409 navigate to the page that owns the spec\'s model.',
    "",
    "    ## Why (verified failure)",
    "    DEFAULT_URL hardcodes ?ship=ougen_8 while the multi-model spec file covers",
    "    137 models. Without this, specs of other models run against ougen_8 and produce",
    "    FALSE FAILs (observed: B-ACTION-003 expected touch_idle3 but saw touch_idle4 -",
    "    on its own model adag~ the product is correct).",
    '    """',
    "    import time as _t",
    "    sep = '&' if '?' in base_url else '?'",
    "    target = base_url.split('?ship=')[0] + '?ship=' + str(model)",
    '    ob.send_cmd("Page.navigate", {"url": target})',
    "    t0 = _t.time()",
    "    while _t.time() - t0 < budget:",
    "        _t.sleep(0.5)",
    "        g = ob.ev(\"(()=>{try{var f=window.GALLERY;\"",
    '                  "return !!(f&&f.ships&&f.ships.length);"',
    '                  "}catch(e){return false;}})()")',
    "        if g is True:",
    "            break",
    "    wait_model(ob, budget=budget)",
    "    return target",
    "",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    if 'def nav_to_model' in text:
        print('already patched')
        return 0

    # ① 插入 nav_to_model（放在 wait_model 之后）
    si = None
    for i, l in enumerate(lines):
        if l.startswith('def wait_model('):
            si = i
            break
    if si is None:
        print('FAIL: cannot find wait_model')
        return 1
    ei = si
    while ei < len(lines) and not (lines[ei].startswith('def ') and ei > si):
        ei += 1
    lines[ei:ei] = NAV_HELPER
    print('inserted nav_to_model before L%d' % (ei + 1))

    # ② 主循环里按 spec.model 导航
    # 找 for 循环中调用 run_action / run_state_set 的地方，前插 nav
    patched = 0
    for i, l in enumerate(lines):
        if 'run_action(ob, sp' in l or 'run_state_set(ob, sp' in l:
            ind = l[:len(l) - len(l.lstrip())]
            prev = lines[i - 1].strip() if i > 0 else ''
            if 'nav_to_model' in prev:
                continue
            lines.insert(i, ind + 'nav_to_model(ob, args.url, sp.get("model") or "")')
            patched += 1
            print('inserted nav before L%d' % (i + 1))
    if not patched:
        print('WARN: no run_action/run_state_set call site patched')

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())