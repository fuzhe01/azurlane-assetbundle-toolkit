#!/usr/bin/env python3
"""S998：把 D2 的 **21 个 FAIL** 逐条定性 —— 用页面自己的 `__l2FireDbg.pill` 作证据。

## 为什么这个判据可信（与前面五次失败的区别）
```
index.html:8550-8556  __l2FireDbg = {name, t, amType, act, num, prm, ok, pill}
                      pill = document.getElementById('l2Hit').textContent
                                   —— **页面自己在动作没播时写给用户看的提示文字**
⇒ 它不是我们推断的，是产品自己写的拒绝原因
```
首次实测（`aijier_3`，`.diag/_probe997.py`）：
```
TouchIdle   ok=false  pill="部位 TouchIdle → touch_idle（type=1 参数 Paramtouch_idle=0.00
                       偏离 10 超过 ±2.50，不播）"
TouchHead   noAm=true（ACTION_MAP 无该区 ⇒ 走 std-convention 直接播）
```
⇒ 根因：`type=1` 是 **DRAG_TIME_ACTION**，要求参数值落在 `num ± 2.5` 才播；
   判据拿"点一次"去验它，参数恒为 0（`num=10`）⇒ 必然不播。
⇒ **不是派发链断，是判据用错了触发方式。**

## 五类（互斥，每类都带 pill 原文）
```
GATED_IGNORE      __l2GateDbg.blocked == 'ignore_action'
FIRE_REJECT_DRAGTIME  ok:false 且 pill 含 'type=1' / '偏离' ⇒ DRAG_TIME 参数门
FIRE_REJECT_OTHER     ok:false 且 pill 是别的原因（原文照抄）
NO_AM             noAm:true（ACTION_MAP 无该区）
FIRE_OK_NOGROUP   ok:true 但组名没变
FIRE_OK           组名变了（本来就没问题）
```

用法：
  py -3 scripts/diag/classify_fail_with_pill.py --batches .diag/d2g_b1.json,.diag/d2g_b2.json,.diag/d2g_b3.json,.diag/d2g_b4.json
"""
import argparse
import json
import os
import sys
import time
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'

JS_STATE = ("(()=>{try{const s=window.__l2StateData&&window.__l2StateData();"
            "return JSON.stringify({group:String((s&&s.actionName)||'')});}catch(e){return '{}'}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
JS_FIRE = ("(()=>{try{const f=window.__l2FireTrigger;"
           "if(typeof f!=='function') return JSON.stringify({no_exit:true});"
           "window.__l2GateDbg=null;"
           "const r=f('%s');"
           "return JSON.stringify({ret:(typeof r==='string'?JSON.parse(r):r),"
           "fireDbg:window.__l2FireDbg||null, gateDbg:window.__l2GateDbg||null});"
           "}catch(e){return JSON.stringify({thrown:String(e)});}})()")
JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")


def jload(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


def wait_model(pg, budget=120):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.5)
        try:
            if pg.ev(JS_READY) is True:
                time.sleep(1.2)
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def nav(pg, model):
    import cdp_wait
    url = BASE + '?ship=' + model
    try:
        pg.cmd('Page.navigate', {'url': url})
    except Exception:  # noqa: BLE001
        pass
    ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
    if not ok:
        return False
    return wait_model(pg, budget=120)


def classify(d):
    ret = d.get('ret') or {}
    fdbg = d.get('fireDbg') or {}
    gdbg = d.get('gateDbg') or {}
    pill = str(fdbg.get('pill') or '')
    if d.get('no_exit'):
        return 'UNMEASURABLE', 'NO_FIRE_TRIGGER_EXIT'
    if d.get('thrown'):
        return 'UNMEASURABLE', 'THROWN ' + str(d['thrown'])[:60]
    if ret.get('noAm'):
        return 'NO_AM', 'ACTION_MAP 无该区'
    if gdbg.get('blocked') == 'ignore_action':
        return 'GATED_IGNORE', 'gate=cg:%s' % gdbg.get('cg')
    if ret.get('ok') is False:
        if 'type=1' in pill or '偏离' in pill:
            return 'FIRE_REJECT_DRAGTIME', pill
        return 'FIRE_REJECT_OTHER', pill
    if ret.get('ok') is True:
        return 'FIRE_OK', pill
    return 'UNMEASURABLE', json.dumps(d, ensure_ascii=False)[:100]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batches', required=True)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--out', default='.diag/fail_pill.json')
    a = ap.parse_args()

    fails = []
    for p in [x.strip() for x in a.batches.split(',') if x.strip()]:
        d = json.load(open(p if os.path.isabs(p) else os.path.join(_ROOT, p),
                          encoding='utf-8'))
        for r in (d.get('rows') or []):
            if r.get('pseudo') or str(r.get('area') or '').startswith('('):
                continue
            if r.get('verdict') == 'FAIL' and str(r.get('kind')) != '2g-order':
                fails.append((r['model'], str(r['area'])))
    fails = sorted(set(fails))
    if a.limit:
        fails = fails[:a.limit]
    by_model = {}
    for m, ar in fails:
        by_model.setdefault(m, []).append(ar)
    print('=' * 94)
    print('FAIL 用 pill 定性：%d 个区 / %d 个模型' % (len(fails), len(by_model)))
    print('=' * 94)

    import cdp_helper
    os.environ.setdefault('AL_GPU', '1')
    res = []
    pg = cdp_helper.open_page(BASE + '?ship=' + sorted(by_model)[0],
                              win=(1400, 1000), tag='pill')
    try:
        for mi, m in enumerate(sorted(by_model), 1):
            if not nav(pg, m):
                for ar in by_model[m]:
                    res.append({'model': m, 'area': ar, 'verdict': 'MODEL_NOT_READY'})
                print('[%2d/%d] %-16s ⊘ 未就绪' % (mi, len(by_model), m))
                continue
            time.sleep(0.6)
            for ar in by_model[m]:
                pg.ev(JS_PLAY % 'idle')
                time.sleep(1.3)
                b = jload(pg.ev(JS_STATE), {}).get('group')
                d = jload(pg.ev(JS_FIRE % ar), {})
                time.sleep(1.2)
                c = jload(pg.ev(JS_STATE), {}).get('group')
                v, why = classify(d)
                if v == 'FIRE_OK' and c != b:
                    v, why = 'FIRE_OK_GROUPCHANGED', '%r → %r' % (b, c)
                res.append({'model': m, 'area': ar, 'before': b, 'after': c,
                            'verdict': v, 'why': why,
                            'fire_dbg': d.get('fireDbg')})
                print('  %-16s %-14s %r→%r  **%s**  %s'
                      % (m, ar, b, c, v, str(why)[:96]))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    cc = Counter(r['verdict'] for r in res)
    print('\n' + '=' * 94)
    print('FAIL 定性结果（%d 个区）' % len(res))
    for k, v in sorted(cc.items(), key=lambda x: -x[1]):
        print('  %-26s %3d  %5.1f%%' % (k, v, 100.0 * v / max(1, len(res))))
    print('\n判据核对：')
    print('  守恒：Σ %d == 输入 %d ⇒ %s'
          % (sum(cc.values()), len(fails), 'OK' if sum(cc.values()) == len(fails) else '✗'))
    print('  有 pill 原文的条数 %d / %d'
          % (sum(1 for r in res if (r.get('fire_dbg') or {}).get('pill')), len(res)))
    print('=' * 94)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'rows': res,
               'verdicts': dict(cc)},
              open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())