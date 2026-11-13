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
# ★ 2026-11-13（审核 P0-5）：判定「值已稳定」的阈值。
#   真源 `saveData` 存 `parameterTargetValue`，页面只能读当前渲染值；
#   有 smooth 时当前值仍在朝目标收敛 ⇒ 连读两次差 < 此阈值才算稳定，
#   稳定后当前值即等于目标值（真源 :821 `|cur-target|<0.05` 直接到位）。
#   不稳定 ⇒ 判 STALE 不进分母，不静默当 PASS。
STABLE_TOL = 0.02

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
# ⚠️ `c.getParameterCount`（不带括号）是**方法引用**，`JSON.stringify` 会把它丢掉
#    ⇒ JSON 里没有 nParam 键 ⇒ 判据恒 False（审核第十八轮 P0-A）
JS_ID = ("(()=>{try{const c=window.__l2CoreRef?window.__l2CoreRef():null;"
         "const r=window.__l2Rows?window.__l2Rows():null;"
         "const sig=(r&&r.length)?String((r[0]||{}).draw||'')+'@'+r.length:'';"
         "const np=(c&&typeof c.getParameterCount==='function')?c.getParameterCount():0;"
         "return JSON.stringify({nParam:np,"
         "nRows:(r&&r.length)||0, rowSig:sig, mark:(window.__d4dMark||0),"
         "coreSame:(window.__l2CoreRef&&window.__d4dCoreA)?(window.__l2CoreRef()===window.__d4dCoreA):null});}"
         "catch(e){return JSON.stringify({err:String(e)})}})()")
# 切走前钉一个 core 指针，切回后断言它**变了**（core 真的重建）
JS_CORE_PIN = ("(()=>{try{window.__d4dCoreA=window.__l2CoreRef();"
               "window.__d4dM_ref0=(window.__l2ModelRef?window.__l2ModelRef():null);"
               "return 'OK'}catch(e){return 'EXC'}})()")
JS_REF_CHG = ("(()=>{try{const r1=(window.__l2ModelRef?window.__l2ModelRef():null);"
              "return JSON.stringify({changed:(r1!==window.__d4dM_ref0),"
              "has0:!!window.__d4dM_ref0, has1:!!r1});}"
              "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_SHIP_ID = ("(()=>{try{return (typeof curShip!=='undefined'&&curShip)"
              "?String(curShip.id||''):'';}catch(e){return ''}})()")
JS_SHIP = JS_SHIP_ID
JS_SKIN_CHK = ("(()=>{try{return (typeof curSkin!=='undefined'&&curSkin)"
               "?String(curSkin.key||''):'';}catch(e){return ''}})()")
# ★ P0-5 三读数
JS_PERSIST = ("(()=>{try{return JSON.stringify({""applied:(typeof window.__l2PersistApplied==='function')?window.__l2PersistApplied():null,""pending:(typeof window.__l2PersistPending==='function')?window.__l2PersistPending():null});}""catch(e){return JSON.stringify({err:String(e)})}})()")
JS_GROUP = ("(()=>{try{const s=window.__l2StateData?window.__l2StateData():null;""return String((s&&s.actionName)||'');}catch(e){return ''}})()")
JS_LS_KEY = ("(()=>{try{const k=%r;return localStorage.getItem(k);}""catch(e){return null}})()")
# ⚠️ `COSTUME_DEFAULT_ON = {}`（:1953）⇒ 桶**天然永远空**
#    ⇒ 只读 keys 的判据等于"从没被行使"；必须先用产品入口造出非空桶
JS_PINS = ("(()=>{try{const p=window.__l2PinsOf?window.__l2PinsOf():{};"
           "const ks=Object.keys(p||{}).sort();"
           "return JSON.stringify({n:ks.length,keys:ks.slice(0,8),"
           "digest:ks.map(k=>k+'='+JSON.stringify(p[k])).join('|').slice(0,400)});}"
           "catch(e){return JSON.stringify({err:String(e)})}})()")
# 用产品入口 `__l2CostumeById(id)` 造桶（内部调 costumeToggle）
# ★ 造桶时**必须排除被测参数本身**，否则 `__l2CostumeById` 会把它的值覆盖成 max
#   （实测 COSTUME[aerbien_3] 前 3 项里就有 touch_drag1）
JS_COSTUME_MAKE = """(()=>{try{
  const excl=String(%r||'').toLowerCase();
  const b=window.__l2CostumeBoxes?window.__l2CostumeBoxes():null;
  let list=null;
  if(Array.isArray(b)) list=b;
  else if(b&&Array.isArray(b.items)) list=b.items;
  else if(b&&b.rows) list=b.rows;
  if(!list||!list.length) return 'NO_ITEMS';
  const made=[]; let tried=0;
  for(const it0 of list){
    if(tried>=3) break;
    const id=(it0&&(it0.id||it0.key))||null;
    if(!id) continue;
    if(String(id).toLowerCase()===excl) continue;     /* ★ 排除被测参数 */
    tried++;
    try{ const r=window.__l2CostumeById(id);
         if(r&&r.ok) made.push({id:id, ret:r.ret, pin:r.pin}); }catch(e){}
  }
  return JSON.stringify({tried:tried, made:made});
}catch(e){return 'EXC '+e}})()"""
# 阴性对照：把哨兵写进**当前皮肤**的桶（不是别的皮肤）
JS_SKINS = ("(()=>{try{const ks=(typeof curShip!=='undefined'&&curShip&&curShip.skins)"
            "?curShip.skins.map(x=>x.key):[];"
            "const cur=(typeof curSkin!=='undefined'&&curSkin)?curSkin.key:null;"
            "return JSON.stringify({keys:ks,cur:cur});}catch(e){return JSON.stringify({err:String(e)})}})()")
# 阴性对照：把参数改到远离拖后值
JS_INJECT = ("(()=>{try{const c=window.__l2CoreRef();const i=c.getParameterIndex('%s');"
             "if(i<0) return 'NO_PARAM';c.setParameterValueByIndex(i,0.7);"
             "return String(c.getParameterValueByIndex(i));}catch(e){return 'EXC '+e}})()")
# ★ 2026-11-13（审核 P0：用例构造缺陷）**必须走产品落盘路径**
#   真源 saveData 发生在**松手**（live2ddrag.lua:278 stopDrag → :1442 saveData），
#   页面等价物是 `_saveDragTargets(cfg)`（index.html:9896，松手处 :13924 调用）。
#   ⚠️ 若只 `setParameterValueByIndex` 注入 core 而不落盘，切回后 localStorage 是空的
#   ⇒ 参数必然回到 startValue ⇒ 判 FAIL **是被测用例的错，不是产品缺陷**。
#   本片段：按 draw 名取出真源行对象，再调产品自己的落盘函数。
JS_SAVE_VIA_PRODUCT = """(()=>{try{
  const w=String(%r||'').toLowerCase();
  const rows=(window.__l2Rows&&window.__l2Rows())||[];
  const cfg=rows.find(x=>x && String(x.draw||'').toLowerCase()===w);
  if(!cfg) return JSON.stringify({err:'NO_ROW'});
  if(typeof window.__l2SaveDragTargets!=='function')
    return JSON.stringify({err:'NO_SAVE_ENTRY'});
  const r=window.__l2SaveDragTargets(cfg);
  /* 回读 localStorage，证明确实写进去了 */
  let got=null;
  try{
    const g=window.GALLERY, sh=(typeof curShip!=='undefined')?curShip:null;
    const skin=(typeof curSkin!=='undefined'&&curSkin)?curSkin.key:'';
    const sid=sh?String(sh.id||''):'';
    const dn='l2d_drag_'+String(cfg.id||cfg.param)+'_'+skin+'_'+sid+'_target';
    got=localStorage.getItem(dn);
  }catch(e){}
  return JSON.stringify({saved:!!r, cfg:{id:cfg.id,param:cfg.param,draw:cfg.draw,
    revert:cfg.revert,save_parameter:cfg.save_parameter}, lsTarget:got});
}catch(e){return JSON.stringify({err:String(e)})}})()"""
# 阴性对照：pins 桶塞一个别的模型键
# （重复定义已删，保留第一份）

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


JS_SWITCH_OTHER = """(()=>{try{
  const g=window.GALLERY; if(!g||!g.ships) return 'NO_SHIPS';
  if(typeof openShip!=='function') return 'NO_FN';
  const cur=(typeof curShip!=='undefined'&&curShip)?String(curShip.id||''):'';
  const other=g.ships.find(s=>String(s.id||'')!==cur&&(s.live2dSkins||[]).length);
  if(!other) return 'NO_OTHER';
  openShip(other);
  return 'OK:'+String(other.id||'');
}catch(e){return 'EXC '+e}})()"""
JS_PIN_INJECT = """(()=>{try{
  const b=window.__costumePinsByModel;
  if(!b) return 'NO_MAP';
  const cur=(typeof curSkin!=='undefined'&&curSkin)?String(curSkin.key||''):'?';
  b[cur]=b[cur]||{};
  b[cur]['__d4d_sentinel__']=1;
  return 'OK:'+cur;
}catch(e){return 'EXC '+e}})()"""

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
                    at, p1, _ls_after = None, None, None
                    for _dx, _dy in _dirs:
                        _at = drag(pg, c['area'], _dx, _dy)
                        _v1 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                        if p1 is None or abs((_v1 or 0) - (p0 or 0)) > abs((p1 or 0) - (p0 or 0)):
                            p1, at = _v1, _at
                        pg.ev(JS_PLAY % 'idle')
                        time.sleep(0.5)
                        if abs((_v1 or 0) - (p0 or 0)) > TOL:
                            break
                    # ★ P0-5a：拖完立刻读存档键（键名 = l2d_drag_<id|param>_<sk.key>_<ship.id>_target）
                    _shipid = str(pg.ev("(()=>{try{const g=window.GALLERY;"
                                        "const cur=(typeof curShip!=='undefined'&&curShip)?curShip:null;"
                                        "return cur?String(cur.id||''):''}catch(e){return ''}})()") or '')
                    _sk_now = str(pg.ev(JS_SKIN_CHK) or '')
                    _row = {}
                    for _r in (json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                                           'ship_l2d_map.json'),
                                              encoding='utf-8')).get(m) or []):
                        if str(_r.get('draw') or '') == str(c.get('area')):
                            _row = _r
                            break
                    _ls_key = 'l2d_drag_%s_%s_%s_target' % (
                        str(_row.get('id') or c.get('param')), _sk_now, _shipid)
                    _ls_after = pg.ev(JS_LS_KEY % _ls_key)
                    _grp = str(pg.ev(JS_GROUP) or '')
                    id0 = jl(pg.ev(JS_ID), {})
                    # ★ C：同页换**船**（不是换皮肤）
                    _cur_id = str(pg.ev(JS_SHIP_ID) or '')
                    _cur_skin0 = str(pg.ev(JS_SKIN_CHK) or '')
                    _made = pg.ev(JS_COSTUME_MAKE % str(c.get('param') or ''))  # ★ 造桶（排除被测参数）
                    time.sleep(0.4)
                    pins0 = jl(pg.ev(JS_PINS), {})
                    pg.ev(JS_CORE_PIN)                  # ★ P0-A 钉 core 指针
                    pg.ev("(()=>{try{window.__d4dMark=Date.now();return 1}catch(e){return 0}})()")
                    mk0 = pg.ev("(()=>{try{return window.__d4dMark||0}catch(e){return 0}})()")
                    r1 = pg.ev(JS_SWITCH_OTHER)
                    time.sleep(3.5)
                    id_mid = jl(pg.ev(JS_ID), {})
                    if a.inject:
                        pg.ev(JS_PIN_INJECT)
                        time.sleep(0.3)
                    # ⚠️ 必须用**切走前**读到的那个皮肤
                    #    旧写法在切走**之后**读、得到的是别的皮肤（kubo_2）
                    _cur_skin = _cur_skin0
                    r2 = pg.ev(JS_SWITCH_BACK % (_cur_id, _cur_skin))
                    time.sleep(3.5)
                    _back_skin = str(pg.ev(JS_SKIN_CHK) or '')
                    if _cur_skin and _back_skin and _back_skin != _cur_skin:
                        rows.append({'model': m, 'kind': kind,
                                     'skip': 'BACK_SKIN_MISMATCH',
                                     'case': c, 'from_skin': _cur_skin,
                                     'back_skin': _back_skin})
                        print('  %-16s [%-6s] ⊘ 切回皮肤不一致 %r→%r'
                              % (m, kind, _cur_skin, _back_skin))
                        continue
                    id1 = jl(pg.ev(JS_ID), {})
                    p2 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                    pins1 = jl(pg.ev(JS_PINS), {})
                    _persist = jl(pg.ev(JS_PERSIST), {})
                    _grp_back = str(pg.ev(JS_GROUP) or '')
                    if a.inject:
                        # ★ 2026-11-14：阴性对照必须**注入后等它稳定**再读。
                        #   原写法只 sleep 0.3s 就取 p2 ⇒ 值仍在动 ⇒ 被判 STALE（不进分母）
                        #   ⇒ **阴性对照失效**（无法证明"注入的残留能被判 FAIL"）。
                        #   现在：注入 → 轮询直到两次读数稳定（最多 3s）→ 再取 p2。
                        pg.ev(JS_INJECT % c['param'])
                        _prev = None
                        for _ in range(12):
                            time.sleep(0.25)
                            _v = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                            if (isinstance(_prev, (int, float)) and isinstance(_v, (int, float))
                                    and abs(_v - _prev) <= STABLE_TOL):
                                p2 = _v
                                break
                            _prev = _v
                            p2 = _v
                        print('       [inject] 注入后稳定读数 p2=%r' % (p2,))
                    if not a.inject:
                        # ⚠️ 注入模式**不能**再 play('idle')：那会把注入的 0.7 冲掉
                        #    ⇒ 后面稳定性检查读到的是被冲后的值 ⇒ 阴性对照恒 STALE（失效）。
                        #    非注入模式保留原行为（切回后回待机是正常路径）。
                        pg.ev(JS_PLAY % 'idle')
                        time.sleep(1.0)
                    # ★ 2026-11-13（审核 P0-5）：**取值必须"稳定后"**。
                    #   真源 `saveData` 存的是 `parameterTargetValue`（live2ddrag.lua:1448），
                    #   而 `getParameterValueByIndex` 读的是**当前渲染值**；有 smooth 时两者不等。
                    #   页面没有「目标值」只读出口 ⇒ 折中：连读两次，相邻差 < STABLE_TOL 才算稳定，
                    #   此时当前值已收敛到目标值（真源 :821 `|cur-target|<0.05` 就直接到位）。
                    #   ⚠️ 不稳定 ⇒ 判 STALE，不进分母（不许静默当 PASS）。
                    _p2a = p2
                    time.sleep(0.25)
                    _p2b = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                    _stable = (isinstance(_p2a, (int, float)) and isinstance(_p2b, (int, float))
                               and abs(_p2b - _p2a) <= STABLE_TOL)
                    if not _stable:
                        p2 = _p2b if _p2b is not None else _p2a
                    # 三重证据
                    ev_mark = (mk0 and mk0 == id1.get('mark'))
                    # ⚠️ 不能用「参数数不同」判 core 换没换 —— 同船兄弟皮肤参数数相同（都是 467）
                    #    改用**行内容**（`__l2Rows()[0].draw`）或参数数一起看
                    # ★ P0-2（审核第十九轮）：**合取**，不是 OR
                    #   `__l2CoreRef=()=>core`（index.html:9500）是**每次 renderLive2D 重新注册的新闭包**
                    #   ⇒ `coreSame is False` **恒真**（只要重渲染过）⇒ 单独的指针断言恒绿
                    #   正确判据：切走后行内容变了 AND 切回后行内容回到原样 AND 指针确实换了
                    _sig0 = id0.get('rowSig') or ''
                    _sig_mid = id_mid.get('rowSig') or ''
                    _sig1 = id1.get('rowSig') or ''
                    ev_core = (_sig_mid != _sig0) and (_sig1 == _sig0) \
                        and bool(id1.get('coreSame') is False)
                    # ⚠️ 只比 `nRows` 长度不够（两条船可能行数相同）⇒ 比行内容签名
                    ev_rows = ((_sig1 == _sig0) and (id0.get('nRows') or 0) > 0)
                    # 判定
                    if p2 is None or p1 is None:
                        v = 'NO_DATA'
                    elif not _stable:
                        # 值仍在动（smooth 未收敛）⇒ 本次用例无法判定，不计入分母
                        v = 'STALE'
                    elif abs((p1 or 0) - (p0 or 0)) < TOL:
                        v = 'NO_DELTA'
                    elif kind == 'memory':
                        # 真源 :1447-1449 存 / :1473-1477 取「上次拖到的值」⇒ 切回后应保持
                        v = 'PASS' if abs(p2 - p1) <= max(TOL, 0.02 * abs(p1) + TOL) else 'FAIL'
                    else:
                        # ★ 2026-11-13（审核 P0-4）：**删掉原来的恒绿分支**
                        #   旧写法 `'PASS' if ((sv is None) or (...))` —— start_value 缺失时
                        #   无条件 PASS ⇒ 那些用例根本没过判据却算通过。
                        #   现在：sv is None ⇒ NO_DATA（不进分母），不许 PASS。
                        sv = c.get('start_value')
                        if not isinstance(sv, (int, float)):
                            v = 'NO_DATA'
                        else:
                            v = 'PASS' if abs(p2 - sv) <= max(TOL, 0.02) else 'FAIL'
                    # ★ 2/3/5：pins 判据**独立**（只比键全集；值另记）
                    _pk0 = sorted(pins0.get('keys') or [])
                    _pk1 = sorted(pins1.get('keys') or [])
                    _pin_n = pins0.get('n') or 0
                    if _pin_n < 1:
                        pins_v = 'SKIP_PINS'          # 桶空 ⇒ 判据没被行使，不进分母
                    else:
                        pins_v = 'PASS' if _pk0 == _pk1 else 'FAIL'
                    # ★ 4：切回后必须真的回到待机，否则本次用例无效
                    #   ⚠️ 2026-11-14 修两处：
                    #     a) 原 `_grp_back` 在 L415 读（**尚未 `play('idle')`**）⇒ 读到的是回弹中途
                    #     b) `grp_back` 读不到（null/空串）**不等于**「没回待机」
                    #        ⇒ 读不到只降级为「组名未知」，不否决参数判据
                    #        （实测 revert 态 grp_back=None 而 after_switch 恰等于 start_value，
                    #          参数判据明明是对的，却因组名被整条作废）
                    _grp_after_idle = str(pg.ev(JS_GROUP) or '')
                    if _grp_after_idle == '':
                        _grp_unknown = True          # 读不到 ⇒ 不否决
                    elif not (_grp_after_idle == 'idle'
                              or _grp_after_idle.startswith('idle')):
                        v = 'CASE_INVALID'
                    _evall = ev_mark and ev_core and ev_rows
                    # ★ P0-6：证据不全 ⇒ EVIDENCE_GAP（不进 PASS/FAIL 分母）
                    if v in ('PASS', 'FAIL') and not _evall:
                        v = 'EVIDENCE_GAP'
                    # ★ 5：pins 腿**只**作用于"参数腿已判出 PASS/FAIL"的用例，不改写 NO_DELTA
                    if v in ('PASS', 'FAIL') and pins_v == 'FAIL':
                        v = 'FAIL'
                    print('    [三读数] ls=%r grp=%r persist=%s'
                          % (_ls_after, _grp, _persist))
                    print('  %-16s [%-6s] %-12s p0=%.3f 拖后=%.3f 切回=%.3f ⇒ %-13s '
                          'mark=%s core=%s rows=%s pins=%s→%s(%s)'
                          % (m, kind, c['area'], p0, p1, p2, v,
                             'OK' if ev_mark else '✗',
                             'OK' if ev_core else '✗',
                             'OK' if ev_rows else '✗',
                             pins0.get('n'), pins1.get('n'), pins_v))
                    rows.append({'model': m, 'kind': kind, 'case': c,
                                 'p0': p0, 'after_drag': p1, 'after_switch': p2,
                                 'verdict': v, 'param_verdict': v,
                                 'pins_verdict': pins_v, 'at': at,
                                 'evidence': {'mark': ev_mark, 'core': ev_core,
                                              'rows': ev_rows},
                                 'pins0': pins0, 'pins1': pins1,
                                 'from_ship': _cur_id, 'from_skin': _cur_skin,
                                 'switch': [r1, r2],
                                 'diag3': {'ls_key': _ls_key, 'ls_value': _ls_after,
                                           'group_after_drag': _grp,
                                           'group_after_back': _grp_back,
                                           'persist': _persist}})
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
        # ★ 2026-11-13：把「未进分母」的原因显式打出来，避免"可判数变少"被误读成通过率上升
        _ex = {}
        for r in rows:
            if r.get('kind') == kind and r.get('verdict') not in ('PASS', 'FAIL', None):
                _ex[r['verdict']] = _ex.get(r['verdict'], 0) + 1
        print('  %-8s 可判 %d ｜ PASS %d ｜ FAIL %d%s'
              % (kind, len(ok), npass, len(ok) - npass,
                 ('  ｜ 未进分母 %s' % _ex) if _ex else ''))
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
    # ★ P1-3：有 FAIL / EVIDENCE_GAP / 可判 0 ⇒ 非 0
    _nf = sum(1 for r in rows if r.get('verdict') == 'FAIL')
    _ng = sum(1 for r in rows if r.get('verdict') == 'EVIDENCE_GAP')
    if not _d:
        return 3
    return 0 if (_nf == 0 and _ng == 0) else 4


if __name__ == '__main__':
    sys.exit(main())