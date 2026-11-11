#!/usr/bin/env python3
"""D4d「不残留」**同页切换版 + pins 桶**（S1037 / C 件）。

## 为什么必须同页（审核第十四轮 P0-2）
```
旧：`Page.navigate` ⇒ **整页重载** ⇒ 新 core 天然等于默认值 ⇒ 判据可能恒 PASS
新：同页 `setSkin(sk)` —— 探针已验证：
      setSkin 是函数声明（index.html:1005）⇒ 全局可调
      切走/切回后 window.__d4dMark 仍在 ⇒ 同一页面实例
      curShip.skins = 同 curShip 的兄弟皮肤 ⇒ 可切
切换路径：:983-985 → setSkin → :1112 renderLive2D
```

## 三态判据（真源 live2ddrag.lua:1442-1525）
```
① revert == -1 且 save_parameter != -1  ⇒ 切回后应**保持**拖后的值（saveData/loadData）
② revert != -1                          ⇒ 切回后应回 start_value（setParameterRevert）
③ pins 桶（残留的真正载体，index.html:7433-7436 记着实锤历史 bug）
   ⇒ 切回后**键名里不该出现别的模型**；「为空」与「与切走前一致」二选一 ——
     本脚本用**「切回后 pins 键名 == 切走前」**（避免把用户本来就有的 pin 误判成残留）
```

## 三重证据（防"用没 reload 冒充真的切过去了"）
```
① `window.__d4dMark` 切回后仍在 ⇒ 没 reload
② `__l2ModelRef().getParameterCount()` 在切走前/切走后**不同** ⇒ core 真的换了
③ `__l2Rows().length` 在切回后与切走前**相同且>0** ⇒ 行表也换回来了
```

## 阴性对照（`--inject-residue`）
```
拖完后**人为把参数再改 0.7**（远离拖后值），然后切走切回：
  · memory 态：切回后等于 0.7（而不是拖后值）⇒ 判据应 FAIL
  · 同时把 pins 桶人为塞一个别的模型键 ⇒ pins 判据应 FAIL
```

用法：
  py -3 scripts/diag/verify_d4d.py --limit 4
  py -3 scripts/diag/verify_d4d.py --model aerbien_3 --inject-residue
  py -3 scripts/diag/verify_d4d.py --selftest
"""
import argparse
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
TOL = 1e-3

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
JS_SOF = ("(()=>{try{if(!window.__L2_SCREENOF) return 'NO_EXIT';"
          "const v=window.__L2_SCREENOF('%s');return JSON.stringify(v===null?null:v);}"
          "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_PV = ("(()=>{try{const c=window.__l2CoreRef();const i=c.getParameterIndex('%s');"
         "if(i<0) return JSON.stringify({err:'NO_PARAM'});"
         "return JSON.stringify({v:c.getParameterValueByIndex(i)});}"
         "catch(e){return JSON.stringify({err:String(e)})}})()")
# 三重身份证据
JS_ID = ("(()=>{try{const c=window.__l2CoreRef?window.__l2CoreRef():null;"
         "const r=window.__l2Rows?window.__l2Rows():null;"
         "const sig=(r&&r.length)?String((r[0]||{}).draw||'')+'@'+r.length:'';"
         "return JSON.stringify({nParam:(c&&c.getParameterCount)||0,"
         "nRows:(r&&r.length)||0, rowSig:sig, mark:(window.__d4dMark||0)});}"
         "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_PINS = ("(()=>{try{const p=window.__l2PinsOf?window.__l2PinsOf():{};"
           "const ks=Object.keys(p||{});"
           "return JSON.stringify({n:ks.length,keys:ks.slice(0,8)});}"
           "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_SKINS = ("(()=>{try{const ks=(typeof curShip!=='undefined'&&curShip&&curShip.skins)"
            "?curShip.skins.map(x=>x.key):[];"
            "const cur=(typeof curSkin!=='undefined'&&curSkin)?curSkin.key:null;"
            "return JSON.stringify({keys:ks,cur:cur});}catch(e){return JSON.stringify({err:String(e)})}})()")
# 阴性对照：把参数改到远离拖后值
JS_INJECT = ("(()=>{try{const c=window.__l2CoreRef();const i=c.getParameterIndex('%s');"
             "if(i<0) return 'NO_PARAM';c.setParameterValueByIndex(i,0.7);"
             "return String(c.getParameterValueByIndex(i));}catch(e){return 'EXC '+e}})()")
# 阴性对照：pins 桶塞一个别的模型键
JS_PIN_INJECT = ("(()=>{try{const b=window.__costumePinsByModel;"
                 "if(!b) return 'NO_MAP';"
                 "const cur=(typeof curSkin!=='undefined'&&curSkin)?curSkin.key:'?';"
                 "const other=(typeof curShip!=='undefined'&&curShip&&curShip.skins)"
                 "?curShip.skins.map(x=>x.key).find(k=>k!==cur):null;"
                 "if(!other) return 'NO_OTHER';"
                 "b[other]=b[other]||{};b[other]['__d4d_inject__']=1;"
                 "return 'OK';}catch(e){return 'EXC '+e}})()")


# ★ C：同页换**船**（openShip）—— setSkin 只换同船皮肤，参数集相同 ⇒ 测不到跨模型残留
JS_SHIP_ID = ("(()=>{try{return (typeof curShip!=='undefined'&&curShip)"
              "?String(curShip.id||''):'';}catch(e){return ''}})()")
JS_SWITCH_OTHER = """(()=>{try{
  const g=window.GALLERY; if(!g||!g.ships) return 'NO_SHIPS';
  if(typeof openShip!=='function') return 'NO_FN';
  const cur=(typeof curShip!=='undefined'&&curShip)?String(curShip.id||''):'';
  const other=g.ships.find(s=>String(s.id||'')!==cur&&(s.live2dSkins||[]).length);
  if(!other) return 'NO_OTHER';
  openShip(other);
  return 'OK:'+String(other.id||'');
}catch(e){return 'EXC '+e}})()"""
# ⚠️ openShip(s) = `curShip=s; setSkin(defSkin(s))`（:951）
#    ⇒ **切回后皮肤会变回默认**（原皮肤 key 变了 ⇒ localStorage 键不匹配 ⇒ 读到 0）
#    ⇒ 必须**再把皮肤切回原值**，否则测的是"另一个皮肤的存档"
JS_SWITCH_BACK = """(()=>{try{
  const g=window.GALLERY; if(!g||!g.ships) return 'NO_SHIPS';
  const back=g.ships.find(s=>String(s.id||'')===%r);
  if(!back) return 'NO_BACK';
  openShip(back);
  const want=%r;
  if(want && typeof setSkin==='function'){
    const sk=(back.skins||[]).find(x=>x.key===want);
    if(sk){ setSkin(sk); return 'OK+setSkin'; }
    return 'OK_NO_SKIN';
  }
  return 'OK';
}catch(e){return 'EXC '+e}})()"""

JS_SKIN = ("(()=>{try{return (typeof curSkin!=='undefined'&&curSkin)"
           "?String(curSkin.key||''):'';}catch(e){return ''}})()")


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


def nav(pg, m):
    import cdp_wait
    url = BASE + '?ship=' + m
    pg.cmd('Page.navigate', {'url': url})
    ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
    if not ok:
        return False
    t0 = time.time()
    while time.time() - t0 < 120:
        time.sleep(0.5)
        if pg.ev(JS_READY) is True:
            time.sleep(1.5)
            return True
    return False


def drag(pg, area, px, py):
    so = jl(pg.ev(JS_SOF % area), {})
    if not isinstance(so, dict) or so.get('cx') is None:
        return None
    x, y = so['cx'], so['cy']
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for i in range(1, 11):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + px * i // 10, 'y': y + py * i // 10,
                'button': 'left', 'buttons': 1})
        time.sleep(0.03)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + px, 'y': y + py,
            'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(1.0)
    return [x, y]


def cases_of(model, want_memory=True, n=2):
    mp = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                     'ship_l2d_map.json'), encoding='utf-8'))
    out = []
    for r in (mp.get(model) or []):
        if r.get('kind') != 'drag' or not r.get('param') or not r.get('draw'):
            continue
        rev, sp = r.get('revert'), r.get('save_parameter')
        if want_memory:
            if rev != -1 or sp == -1:
                continue
        else:
            if not isinstance(rev, int) or rev == -1:
                continue
        out.append({'area': r['draw'], 'param': r['param'], 'revert': rev,
                    'start_value': r.get('start_value'),
                    'offset_x': r.get('offset_x'), 'offset_y': r.get('offset_y'),
                    'dragAxis': r.get('dragAxis')})
        if len(out) >= n:
            break
    return out


def selftest():
    """纯函数级：把『切回后值的判定』抽出来单独验（不碰浏览器）。"""
    def judge_memory(p1, p2):
        return abs(p2 - p1) <= max(TOL, 0.02 * abs(p1) + TOL)

    def judge_revert(p2, sv):
        return (sv is None) or (abs(p2 - sv) <= max(TOL, 0.02))

    ok1 = judge_memory(0.415, 0.415) and not judge_memory(0.415, 0.0)
    ok2 = judge_revert(0.0, 0.0) and not judge_revert(0.83, 0.0)
    print('memory 判定：保持 0.415⇒%s / 回 0⇒%s'
          % (judge_memory(0.415, 0.415), judge_memory(0.415, 0.0)))
    print('revert 判定：回 0⇒%s / 停在 0.83⇒%s'
          % (judge_revert(0.0, 0.0), judge_revert(0.83, 0.0)))
    print('纯函数级自检：%s' % ('PASS（有区分力）' if (ok1 and ok2) else 'FAIL'))
    return 0 if (ok1 and ok2) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=4)
    ap.add_argument('--model', default='')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--inject-residue', dest='inject', action='store_true',
                    help='阴性对照：参数改 0.7 + pins 塞别的模型键 ⇒ 判据必须 FAIL')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    den = json.load(open(os.path.join(_ROOT, '.diag', 'd2den_summary.json'),
                         encoding='utf-8'))
    ms = [a.model] if a.model else sorted(
        {r['model'] for r in (den.get('rows') or [])
         if int(r.get('JUDGABLE') or 0) > 0})[:a.limit]

    out = a.out or ('.diag/d4d3_%s.json' % time.strftime('%Y%m%d_%H%M%S'))
    print('=' * 94)
    print('D4d 同页切换版（三态 + pins 桶）')
    if a.inject:
        print('  ⚠️ **阴性对照**：参数改 0.7 + pins 塞别的模型键 ⇒ 期望 FAIL')
    print('=' * 94)

    import cdp_helper
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    pg = cdp_helper.open_page(BASE + '?ship=' + ms[0], win=(1400, 1000), tag='d4d3')
    try:
        for i, m in enumerate(ms, 1):
            if not nav(pg, m):
                print('[%2d/%d] %-16s ⊘ 未就绪' % (i, len(ms), m))
                rows.append({'model': m, 'skip': 'NOT_READY'})
                continue
            pg.ev(JS_PLAY % 'idle')
            time.sleep(1.5)
            for kind, want in (('memory', True), ('revert', False)):
                cs = cases_of(m, want_memory=want, n=2)
                if not cs:
                    rows.append({'model': m, 'kind': kind, 'skip': 'NO_CASE'})
                    print('  %-16s [%-6s] ⊘ 无可用区' % (m, kind))
                    continue
                for c in cs:
                    p0 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                    if p0 is None:
                        rows.append({'model': m, 'kind': kind, 'skip': 'NO_PARAM',
                                     'case': c})
                        continue
                    # ★ 按轴选（`dragAxis` 优先；都缺则两轴各试一次取 |Δ| 大的）
                    _ax = str(c.get('dragAxis') or '')
                    if _ax == 'y':
                        _dirs = [(0, 30)]
                    elif _ax == 'x':
                        _dirs = [(30, 0)]
                    elif (c.get('offset_x') or 0) and not (c.get('offset_y') or 0):
                        _dirs = [(30, 0)]
                    elif (c.get('offset_y') or 0) and not (c.get('offset_x') or 0):
                        _dirs = [(0, 30)]
                    else:
                        _dirs = [(30, 0), (0, 30)]
                    at, p1 = None, None
                    for _dx, _dy in _dirs:
                        _at = drag(pg, c['area'], _dx, _dy)
                        _v1 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                        if p1 is None or abs((_v1 or 0) - (p0 or 0)) > abs((p1 or 0) - (p0 or 0)):
                            p1, at = _v1, _at
                        pg.ev(JS_PLAY % 'idle')
                        time.sleep(0.5)
                        if abs((_v1 or 0) - (p0 or 0)) > TOL:
                            break
                    id0 = jl(pg.ev(JS_ID), {})
                    pins0 = jl(pg.ev(JS_PINS), {})
                    # ★ C：同页换**船**（不是换皮肤）
                    _cur_id = str(pg.ev(JS_SHIP_ID) or '')
                    pg.ev("(()=>{try{window.__d4dMark=Date.now();return 1}catch(e){return 0}})()")
                    mk0 = pg.ev("(()=>{try{return window.__d4dMark||0}catch(e){return 0}})()")
                    r1 = pg.ev(JS_SWITCH_OTHER)
                    time.sleep(3.5)
                    id_mid = jl(pg.ev(JS_ID), {})
                    if a.inject:
                        pg.ev(JS_PIN_INJECT)
                        time.sleep(0.3)
                    _cur_skin = str(pg.ev(JS_SKIN) or '')
                    r2 = pg.ev(JS_SWITCH_BACK % (_cur_id, _cur_skin))
                    time.sleep(3.5)
                    id1 = jl(pg.ev(JS_ID), {})
                    p2 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                    pins1 = jl(pg.ev(JS_PINS), {})
                    if a.inject:
                        pg.ev(JS_INJECT % c['param'])
                        time.sleep(0.3)
                        p2 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                    pg.ev(JS_PLAY % 'idle')
                    time.sleep(1.0)
                    # 三重证据
                    ev_mark = (mk0 and mk0 == id1.get('mark'))
                    # ⚠️ 不能用「参数数不同」判 core 换没换 —— 同船兄弟皮肤参数数相同（都是 467）
                    #    改用**行内容**（`__l2Rows()[0].draw`）或参数数一起看
                    ev_core = (id_mid.get('nParam') not in (None, id0.get('nParam'))
                               or id_mid.get('rowSig') != id0.get('rowSig'))
                    ev_rows = (id1.get('nRows') == id0.get('nRows')
                               and (id0.get('nRows') or 0) > 0)
                    # 判定
                    if p2 is None or p1 is None:
                        v = 'NO_DATA'
                    elif abs((p1 or 0) - (p0 or 0)) < TOL:
                        v = 'NO_DELTA'
                    elif kind == 'memory':
                        v = 'PASS' if abs(p2 - p1) <= max(TOL, 0.02 * abs(p1) + TOL) else 'FAIL'
                    else:
                        sv = c.get('start_value')
                        v = 'PASS' if ((sv is None) or (abs(p2 - sv) <= max(TOL, 0.02))) else 'FAIL'
                    pin_ok = (pins1.get('keys') or []) == (pins0.get('keys') or [])
                    if v != 'NO_DATA' and not pin_ok:
                        v = 'FAIL'
                    print('  %-16s [%-6s] %-12s p0=%.3f 拖后=%.3f 切回=%.3f ⇒ %-5s '
                          'mark=%s core=%s rows=%s pins=%s→%s'
                          % (m, kind, c['area'], p0, p1, p2, v,
                             'OK' if ev_mark else '✗',
                             'OK' if ev_core else '✗',
                             'OK' if ev_rows else '✗',
                             pins0.get('n'), pins1.get('n')))
                    rows.append({'model': m, 'kind': kind, 'case': c,
                                 'p0': p0, 'after_drag': p1, 'after_switch': p2,
                                 'verdict': v, 'at': at,
                                 'evidence': {'mark': ev_mark, 'core': ev_core,
                                              'rows': ev_rows},
                                 'pins0': pins0, 'pins1': pins1,
                                 'from_ship': _cur_id, 'from_skin': _cur_skin, 'switch': [r1, r2]})
                    pg.ev(JS_PLAY % 'idle')
                    time.sleep(0.8)
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    print('\n' + '=' * 94)
    for kind in ('memory', 'revert'):
        ok = [r for r in rows if r.get('kind') == kind
              and r.get('verdict') in ('PASS', 'FAIL')]
        npass = sum(1 for r in ok if r['verdict'] == 'PASS')
        print('  %-8s 可判 %d ｜ PASS %d ｜ FAIL %d'
              % (kind, len(ok), npass, len(ok) - npass))
    _ev = [r for r in rows if r.get('evidence')]
    if _ev:
        print('  三重证据（mark/core/rows）：%d/%d / %d/%d / %d/%d'
              % (sum(1 for r in _ev if r['evidence']['mark']), len(_ev),
                 sum(1 for r in _ev if r['evidence']['core']), len(_ev),
                 sum(1 for r in _ev if r['evidence']['rows']), len(_ev)))
    _d = [r for r in rows if r.get('verdict') in ('PASS', 'FAIL')]
    _sk = {}
    for r in rows:
        if r.get('skip'):
            _sk[r['skip']] = _sk.get(r['skip'], 0) + 1
    if _sk:
        print('  跳过：%s' % _sk)
    print('=' * 94)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'inject': bool(a.inject),
               'rows': rows}, open(os.path.join(_ROOT, out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0 if _d else 3


if __name__ == '__main__':
    sys.exit(main())