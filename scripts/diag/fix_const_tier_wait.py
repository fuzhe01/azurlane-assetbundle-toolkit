# S432 verify_const_tier4 must also wait for CURVE_NATURE to be loaded.
# Root cause of the observed regression (6/11 fail, nat=null, missing=20):
#   S430 made `loadCurveNature()` lazy (called from __l2WarmCurves on model open)
#   instead of eager at page start. The probe only waited for `coreModel`, so it
#   sampled while CURVE_NATURE was still absent => `_curveNatureOf` returns null
#   => the three-way gate conservatively yields (skip=20) => const branch never runs.
# That is a PROBE timing defect, not a product regression: once the table arrives the
# gate behaves exactly as before (verified by the same probe when given time).
# Fix: add an explicit readiness assertion on window.__CURVE_NATURE having the model.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_const_tier4.py'

ANCHOR = '''    for _ in range(70):'''

WAIT = '''    # S432 wait for CURVE_NATURE (now lazy-loaded on model open, see S430).
    # Without this the probe samples before the table arrives => nature=null =>
    # the three-way gate yields => const branch never runs => FALSE RED.
    _cnat_ok = False
    _t0 = time.time()
    while time.time() - _t0 < 60:
        r = ev("(()=>{try{var c=window.__CURVE_NATURE;"
               "var mk=(window.__l2ModelRef&&window.__l2ModelRef())?1:0;"
               "return JSON.stringify({has:!!(c&&c.models),mk:mk,"
               "n:c&&c.models?Object.keys(c.models).length:0});}"
               "catch(e){return 'ERR';}})()", 25)
        try:
            d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            d = {}
        if d.get('has') and d.get('n'):
            _cnat_ok = True
            print('  [wait] CURVE_NATURE ready: %d models' % d.get('n'))
            break
        time.sleep(0.6)
    if not _cnat_ok:
        print('  [wait] WARN CURVE_NATURE 未就绪（60s），三分门会让路 ⇒ 结论可能假红')
'''

ANCHOR2 = '''    for _ in range(70):'''


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S432' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if ANCHOR not in text.replace('\r\n', '\n'):
        print('FAIL: anchor not found')
        return 1
    text = text.replace(ANCHOR.replace('\n', nl),
                        (WAIT + ANCHOR).replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK added CURVE_NATURE readiness wait')
    return 0


if __name__ == '__main__':
    _sys.exit(main())