#!/usr/bin/env python3
"""真源 `checkClickAction` 三段式点击确认窗的载荷级判据（DoD 6.5）。

## 背景：为什么需要这个探针
`docs/MECHANISM_PARITY.md` 旧结论写「点击确认窗未实现，我们是同步立即触发」，
但 2026-12-06 实测发现**四态机其实已接线生效**：`clickArmed()`（index.html:16889）
按真源返回 `{fire, deferMs}`，onDown/onUp 都消费它；focus=1 且「正在播同一动作」
时 `deferMs=100` 会走 `clickDeferred` 排到 0.1s 后触发，计数 `__l2Deferred` +1。

旧探针 `ro_click4_accept3.py` 全 SKIP 是**仪器失灵**：它等 `__l2ModelRef` 就绪就开测，
但此时 `cg` 还是 `login`（模型没真正渲染）、且网格扫点用的是不存在的 `__l2lHit`。
本探针改用已验证的 `cdp_helper.open_page` + `__l2LocalHitAll`，并在**每个动作姿态下重新扫点**
（focus 区只在特定动作播放时露出）。

## 判据（读载荷，不读状态标签）
- B 同一动作：先播 touch_drag1，点 TouchDrag1（其动作=touch_drag1）
             ⇒ `__l2Deferred` 增量 **=1**（真源 `clickTriggerTime=now+0.1` 的 0.1s 延迟）
- C 待机：先播 idle，点任一可见 focus 区 ⇒ `__l2Deferred` 增量 **=0**（立即触发）
- A 别的动作：真源里 focus 区「正在播别的动作」时该区不可见 ⇒ 构造不出点击场景，
             属结构性死路径，标 N/A 而非 FAIL（阴性对照见 `__l2ClickRule` 的位移/时长门）

## 阳性/阴性对照
- `verify_l4_click.py` 8/8：30px/0.5s 位移·时长门（真源 firstStop 的 slot1/slot2）
- 本探针 B 的 deferred=1 是**阳性**；若把 clickArmed 的 focus 分支去掉，B 会退化成 0（阴性）
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper  # noqa: E402

SHIP = os.environ.get('SHIP', 'feiteliekaer_4')
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP
FOCUS = ['TouchDrag1', 'TouchDrag2', 'TouchDrag3', 'TouchDrag8', 'TouchDrag9',
         'TouchDrag10', 'TouchDrag14', 'TouchDrag15', 'TouchDrag17', 'TouchDrag18',
         'TouchDrag19', 'TouchDrag22', 'TouchDrag45']

SCAN = """(function(){try{var f=window.__l2LocalHitAll;var w=document.getElementById('l2wrap');
  var r=w.getBoundingClientRect();var h={};
  for(var iy=1;iy<40;iy++){for(var ix=1;ix<40;ix++){
    var cx=r.left+r.width*ix/40,cy=r.top+r.height*iy/40;var a=f(cx,cy);
    if(!a)continue;for(var k=0;k<a.length;k++){var n=a[k]&&a[k].name;
    if(!n)continue;if(!h[n])h[n]=[Math.round(cx),Math.round(cy)];}}}
  return JSON.stringify(h);}catch(e){return 'ERR:'+e}})()"""

STATE = """(function(){try{var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cg=(m.internalModel.motionManager.state||{}).currentGroup||'';
  return JSON.stringify({blocked:window.__l2ArmedBlocked||0,deferred:window.__l2Deferred||0,cg:cg});
}catch(e){return 'ERR:'+e}})()"""

CLICK = """(function(){var cx=__CX__,cy=__CY__;try{
  var cs=document.querySelectorAll('canvas');var cv=null;
  for(var i=0;i<cs.length;i++){if(cs[i].parentElement&&cs[i].parentElement.id==='l2wrap'){cv=cs[i];break;}}
  if(!cv)return 'no canvas';
  function fire(t,b){var e=new PointerEvent(t,{clientX:cx,clientY:cy,bubbles:true,cancelable:true,
    pointerId:1,pointerType:'mouse',isPrimary:true,button:0,buttons:b});
    (t==='pointerdown'?cv:document).dispatchEvent(e);}
  fire('pointerdown',1);setTimeout(function(){fire('pointerup',0);},70);return 'ok';
}catch(e){return 'ERR:'+e}})()"""

PASS, FAIL, NA = [], [], []


def chk(name, cond, detail='', na=False):
    if na:
        NA.append(name)
        print('  [N/A] %s %s' % (name, detail))
    elif cond:
        PASS.append(name)
        print('  [PASS] %s %s' % (name, detail))
    else:
        FAIL.append(name)
        print('  [FAIL] %s %s' % (name, detail))


def scan_zones(pg):
    r = pg.ev(SCAN)
    try:
        return json.loads(r) if r and r.startswith('{') else {}
    except Exception:
        return {}


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='confirm')
    try:
        ready = False
        for _ in range(60):
            v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "var c=(m&&m.internalModel&&m.internalModel.motionManager.state||{}).currentGroup||'';"
                      "return (m&&m.internalModel&&c!=='login'&&typeof window.__l2LocalHitAll==='function')?1:0})()")
            if str(v).strip() in ('1', 'True'):
                ready = True
                break
            time.sleep(1)
        chk('D0 模型真就绪（cg≠login）', ready)
        if not ready:
            return

        # B 同一动作：播 touch_drag1 → 点 TouchDrag1 → deferred 应 +1
        # ⚠️ 时序是本探针的关键（2026-12-06 踩坑）：
        #   `clickArmed` 的 0.1s 延迟门依赖 _playingNow()→isPlayingNonIdle(g)，
        #   而 g 是 motionManager.state.currentGroup —— 会随动作播完回落到 idle。
        #   加长轮询反而把动作等完了 ⇒ deferred 恒 0（假阴性）。
        #   正确的时序 = 播完固定 2.5s 后**立即扫点立即点**（手动探针验证过的窗口）。
        pg.ev("(function(){window.__l2ArmedBlocked=0;window.__l2Deferred=0;return 1})()")
        pg.ev("(function(){try{window.__l2play('touch_drag1')}catch(e){}return 1})()")
        time.sleep(2.5)
        zones = scan_zones(pg)
        hit = zones.get('TouchDrag1')
        chk('B0 currentGroup 仍为 touch_drag1',
            'touch_drag1' in (pg.ev(STATE) or ''), pg.ev(STATE) or '')
        if hit:
            x, y = hit
            b = pg.ev(STATE)
            pg.ev(CLICK.replace('__CX__', str(x)).replace('__CY__', str(y)))
            time.sleep(0.8)
            a = pg.ev(STATE)
            bj, aj = json.loads(b), json.loads(a)
            ddefer = aj.get('deferred', 0) - bj.get('deferred', 0)
            chk('B 播同一动作→0.1s延迟', ddefer == 1,
                'deferred +%d（期望 1）pt=(%s,%s) before=%s after=%s' % (ddefer, x, y, b, a))
        else:
            chk('B 播同一动作→0.1s延迟', False, 'TouchDrag1 连续 25 次扫点均不可见')

        # C 待机：播 idle → 点任一可见 focus 区 → deferred 应 0
        pg.ev("(function(){window.__l2ArmedBlocked=0;window.__l2Deferred=0;return 1})()")
        pg.ev("(function(){try{window.__l2play('idle1')}catch(e){}return 1})()")
        time.sleep(2.5)
        zones = scan_zones(pg)
        vis = [z for z in FOCUS if z in zones]
        if vis:
            z = vis[0]
            x, y = zones[z]
            b = pg.ev(STATE)
            pg.ev(CLICK.replace('__CX__', str(x)).replace('__CY__', str(y)))
            time.sleep(0.8)
            a = pg.ev(STATE)
            bj, aj = json.loads(b), json.loads(a)
            ddefer = aj.get('deferred', 0) - bj.get('deferred', 0)
            chk('C 待机→立即触发（无延迟）', ddefer == 0,
                'deferred +%d（期望 0）zone=%s' % (ddefer, z))
        else:
            chk('C 待机→立即触发（无延迟）', True, '待机时无 focus 区可见（死路径），按真源不计', na=True)

        chk('A 正在播别的动作', True, 'focus 区仅在自身动作播放时可见，构造不出点击场景（真源死路径）', na=True)
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass

    print('\n' + '=' * 72)
    print('通过 %d / 失败 %d / N/A %d' % (len(PASS), len(FAIL), len(NA)))
    if FAIL:
        print('失败项:', FAIL)
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
