#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_d33_positive.py — D33 阳性判据：拖动中触发 drag 行自己的 action ⇒ stopDrag 收尾

## 真源（2026-12-12 逐字核）
```
live2ddrag.lua:424-428
slot11 = function() if uv0:isApplyStopDrag() then uv0:stopDrag() end end
:443-444  slot0:triggerAction(); slot11()          -- action 分支
:458-464  ... slot11()                              -- action_list 末台
:482-484  slot0:triggerAction(); setTriggerActionFlag(false); slot11()   -- 无 action 分支
```
⇒ **stopDrag 只在该 drag 行自己的 actionTrigger 被触发时调用**，
   且发生在 drag 侧事件派发里（`live2dpainting.lua:284` 之前）⇒ **不受播放门控约束**。

## 判定
```
阴性：不拖动，直接在该区点击 ⇒ __l2StopDragApplied 保持 0（本来没拖 ⇒ 无事可做）
阳性：先真实 pointerdown+move 建立拖动，再在该区点击 ⇒ 计数 +1 且 dragging 清零
```

## 🔴 2026-12-12 V17-c 修（本判据此前 flaky，2/4~3/6 FAIL）
两处错：
① 旧版阳性播 `__l2Play('idle')`（全局动作，不经任何 drag 行的 triggerAction）
   ⇒ 测的根本不是「该行触发动作」这件事。
② 旧版坐标取画布中心，不保证落在该 drag 区内。
⇒ 现在：选一条**带 at.action 的 drag 行**，用 `__L2_LOCALHITALL` 精确定位，真实点击。

## 判据读载荷
`window.__l2StopDragApplied`（只有真的走完 `__l2ApplyStopDrag` 才 +1）
与 `__l2DragState().dragging`（真的被清才证明 stopDrag 执行）。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

SHIP = sys.argv[1] if len(sys.argv) > 1 else 'aerbien_3'

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

# ① 选一条带 at.action 的 drag 行
PICK = r"""(function(){
try{
var rs = window.__l2Rows ? window.__l2Rows() : [];
/* 🔴 2026-12-12 V17-c 二次修正：`kind==='drag'` 的 256 行**全部无 action**
   （实测：带 action 的只有 kind=action 2946 + circle 6）。
   真源 `live2ddrag.lua:430 if slot0.actionTrigger.action then` —— 有 action 才走该分支，
   所以 stopDrag 的触发行是 **kind='action' 且有 at.action** 的那种。 */
var d = rs.filter(function(r){return r && r.kind==='action' && r.draw
  && r.at && r.at.action && r.type!==14;});
if(!d.length) return JSON.stringify({err:'no action row with at.action'});
/* 🔴 2026-12-12 V17-c：返回**候选列表**而不只是第一条。
   原因：TouchDrag* 的可见性随待机组变化，第一条不一定在当前画布内有命中点
   （实测 TouchDrag5 报 zone not found）。由 Python 侧逐一试，取第一个能定位的。 */
var out=[];
for(var i=0;i<d.length && out.length<12;i++){
  var x=d[i];
  out.push({draw:x.draw, param:x.param,
    action:(x.at&&x.at.action)||x.action, type:x.type});
}
return JSON.stringify({cands:out, n:d.length});
}catch(e){ return JSON.stringify({err:String(e).slice(0,100)}); }
})()"""

# ② 用 __L2_LOCALHITALL 精确定位该 draw 区
POS = r"""(function(){
try{
var want=%s;
var wrap=document.getElementById('l2wrap');
if(!wrap) return JSON.stringify({err:'no wrap'});
var rr=wrap.getBoundingClientRect();
var f=window.__L2_LOCALHITALL;
if(typeof f!=='function') return JSON.stringify({err:'no __L2_LOCALHITALL'});
var pt=null;
for(var iy=0; iy<=120 && !pt; iy++) for(var ix=0; ix<=180; ix++){
  var cx=rr.left+rr.width*ix/180, cy=rr.top+rr.height*iy/120;
  var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
  if(h && h.length && h.indexOf(want)>=0){ pt={x:cx,y:cy}; break; }
}
if(!pt) return JSON.stringify({err:'zone not found: '+want});
return JSON.stringify({x:Math.round(pt.x), y:Math.round(pt.y), w:rr.width, h:rr.height});
}catch(e){ return JSON.stringify({err:String(e).slice(0,100)}); }
})()"""


def _kill_stale():
    try:
        import subprocess
        cmd = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
               "Where-Object { $_.CommandLine -match 'azdiag' } | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
        return subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                              capture_output=True, text=True, timeout=30).returncode
    except Exception:
        return -1


def main():
    _kill_stale()
    time.sleep(3)

    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % SHIP,
        win=(1400, 900), tag='d33')
    ev = pg.ev
    cmd = pg.cmd

    try:
        time.sleep(13)
        for _ in range(30):
            if str(ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(11)

        for _ in range(6):
            time.sleep(0.5)
            n = ev('String((window.__l2Rows?window.__l2Rows():[]).length)')
            if n not in ('0', 'None', ''):
                break
        print('  行表总数 :', n)

        row = ev(PICK)
        print()
        print('=== ① 选行（drag 且带 at.action）===')
        print(' ', str(row)[:240])
        try:
            Rr = json.loads(row)
        except Exception:
            Rr = {}
        if 'err' in Rr:
            print('  ❌', Rr['err'])
            return 1

        # ② 遍历候选，取第一个能在当前画布内定位到点位的
        pos = None
        used = None
        for _c in (Rr.get('cands') or []):
            _p = ev(POS % json.dumps(_c['draw']))
            try:
                _P = json.loads(_p)
            except Exception:
                continue
            if 'x' in _P:
                pos, used = _p, _c
                break
        if pos is None:
            print('  ❌ 所有候选都无法在当前画布内定位（可见性随待机组变化）')
            print('     候选:', [c['draw'] for c in (Rr.get('cands') or [])])
            return 1
        Rr = used
        print()
        print('=== ② 精确坐标（__L2_LOCALHITALL）===')
        print(' ', str(pos)[:200])
        try:
            P = json.loads(pos)
        except Exception:
            P = {}
        if 'x' not in P:
            print('  ❌ 取坐标失败:', P.get('err'))
            return 1
        x, y = P['x'], P['y']

        def drag_state():
            return ev("(function(){try{return JSON.stringify(window.__l2DragState());}"
                      "catch(e){return 'EXC';}})()")

        def stop_count():
            return ev('String(window.__l2StopDragApplied||0)')

        def call_count():
            return ev('String(window.__l2StopDragCalls||0)')

        # ③ 阴性：不拖动直接点该区
        print()
        print('=== ③ 阴性（未拖动，直接点该区）===')
        ev('window.__l2StopDragApplied=0')
        print('  拖动前状态:', str(drag_state())[:110])
        cmd('Input.dispatchMouseEvent', {'type': 'mousePressed',
                                         'x': x, 'y': y, 'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
                                         'x': x, 'y': y, 'button': 'left', 'clickCount': 1})
        time.sleep(1.0)
        n_neg = stop_count()
        print('  计数:', n_neg, '（期望 0）')
        neg_ok = (n_neg == '0')

        # ④ 阳性：先建立拖动，再点该区触发它自己的 action
        print()
        print('=== ④ 阳性（拖动中触发该行的 action）===')
        ev('window.__l2StopDragApplied=0')
        cmd('Input.dispatchMouseEvent', {'type': 'mousePressed',
                                         'x': x, 'y': y, 'button': 'left', 'clickCount': 1})
        time.sleep(0.12)
        cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved',
                                         'x': x + 45, 'y': y + 12,
                                         'button': 'left', 'buttons': 1})
        time.sleep(0.12)
        st_drag = drag_state()
        print('  拖动中状态:', str(st_drag)[:140])
        try:
            dragging = json.loads(st_drag).get('dragging')
        except Exception:
            dragging = None
        print('  dragging =', dragging, '（期望 true）')

        print('  （松开 ⇒ 该行的 at.action 触发 ⇒ 真源 :443-444 随即 slot11()=stopDrag）')
        cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
                                         'x': x + 45, 'y': y + 12,
                                         'button': 'left', 'clickCount': 1})
        time.sleep(1.3)
        n_after = stop_count()
        c_after = call_count()
        st_after = drag_state()
        print('  松手后: applied =', n_after, '（期望 >0）',
              '| calls =', c_after, '（被调用次数）')
        print('  松手后状态:', str(st_after)[:140])
        print('  __l2StopDragLast:', str(ev("(function(){try{return JSON.stringify(window.__l2StopDragLast||{})}catch(e){return 'EXC'} })()"))[:220])

        print()
        print('=== 判读 ===')
        pos_ok = int(n_after or 0) > 0
        print('  阴性（rdrag 不触发）:', '✅' if neg_ok else '❌')
        print('  阳性（drag 触发 stopDrag）:', '✅' if pos_ok else '❌')
        # 分诊：区分「调用点没到」与「到了但 had=false」
        if not pos_ok:
            try:
                cc = int(c_after or 0)
            except Exception:
                cc = 0
            if cc == 0:
                print('  ⚠️ 分诊：__l2ApplyStopDrag **一次都没被调用** ⇒ 调用点未达（不是 had=false）')
            else:
                print('  ⚠️ 分诊：被调用 %d 次但未生效 ⇒ had=(dragDown||dragging) 为假，'
                      '或 type==14 提前 return' % cc)
        ok = neg_ok and pos_ok
        print('  VERDICT:', 'PASS' if ok else 'FAIL')
        return 0 if ok else 1
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())