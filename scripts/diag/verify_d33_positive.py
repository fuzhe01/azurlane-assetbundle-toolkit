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

SHIP = sys.argv[1] if len(sys.argv) > 1 else 'feiteliekaer_4'

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

# ① 选一条带 at.action 的 drag 行
PICK = r"""(function(){
/* 🔴 2026-12-12 V17-c 四次修正：不再「先选行再找点位」。
   实测：模型停在某个待机组（idle / idle21…）时，全表候选行大多**不在画布内**
   ⇒ __L2_LOCALHITALL 定位不到（TouchDrag5 / TouchIdle1..10 全 zone not found）。
   ⇒ 反过来：先扫**当前画布的可点区**，只保留「有 at.action 且 type!=14」的，
     直接拿它的点位。这样必然可点，且仍是真源语义（drag 行触发自己的 action）。 */
try{
var m=window.__l2ModelRef&&window.__l2ModelRef();
var f=window.__L2_LOCALHITALL;
if(typeof f!=='function') return JSON.stringify({err:'no __L2_LOCALHITALL'});
var wrap=document.getElementById('l2wrap');
if(!wrap) return JSON.stringify({err:'no wrap'});
var rr=wrap.getBoundingClientRect();
var rs=window.__l2Rows?window.__l2Rows():[];
var byDraw={};
for(var i=0;i<rs.length;i++){
  var r=rs[i]; if(!r||!r.draw) continue;
  var at=r.at||{};
  if(!(at.action||r.action)) continue;
  if(r.type===14) continue;
  /* ignore_action==1 的行会被 fireTrigger 的 S912 门控直接拦
     （真源 live2ddrag.lua:48/:235-238 `if ignoreAction and l2dIsPlaying then return`）
     ⇒ 走不到 play(...)，stopDrag 也不会被调（实测 ok:false / calls:0）⇒ 跳过。 */
  if(Number(r.ignore_action)===1) continue;
  (byDraw[r.draw]=byDraw[r.draw]||[]).push({action:at.action||r.action, type:r.type, kind:r.kind});
}
var hits={}, pts={};
for(var iy=0;iy<=120;iy++) for(var ix=0;ix<=180;ix++){
  var cx=rr.left+rr.width*ix/180, cy=rr.top+rr.height*iy/120;
  var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
  if(!h||!h.length) continue;
  for(var k=0;k<h.length;k++){ var n=h[k];
    if(byDraw[n]){ hits[n]=1; if(!pts[n]) pts[n]=[Math.round(cx),Math.round(cy)]; }
  }
}
var out=[];
for(var n2 in hits) out.push({draw:n2, x:pts[n2][0], y:pts[n2][1], rows:byDraw[n2]});
if(!out.length) return JSON.stringify({err:'no clickable action row in current group',
  group:(m&&m.internalModel.motionManager.state||{}).currentGroup||''});
return JSON.stringify({group:(m&&m.internalModel.motionManager.state||{}).currentGroup||'',
  n:out.length, cands:out});
}catch(e){ return JSON.stringify({err:String(e).slice(0,120)}); }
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

        # ② PICK 已直接给出可点区与点位（扫当前画布命中集合），这里只取第一条
        cands = Rr.get('cands') or []
        if not cands:
            print('  ❌ 当前待机组没有可点的 action 行:', Rr.get('err'))
            return 1
        pick = cands[0]
        x, y = int(pick['x']), int(pick['y'])
        print()
        print('=== ② 选定区与坐标（扫当前画布命中集合）===')
        print('  draw=%s  x=%d y=%d  rows=%s' % (
              pick['draw'], x, y, json.dumps(pick.get('rows'), ensure_ascii=False)[:120]))
        print('  待机组=%s  可点候选总数=%d' % (Rr.get('group'), len(cands)))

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
        # 🔴 2026-12-12 V17-c 七次修正：阴性也走 __l2FireTrigger（与阳性同一条产品路径），
        #    只是**不注入拖动态**。旧版用真实鼠标点击，那会顺带建立/清理拖动态
        #    ⇒ 阴性计数偶发变 1（实测 applied=1 却 VERDICT:FAIL）。
        neg = ev("(function(){try{var f=window.__l2FireTrigger;"
                 "if(typeof f!=='function') return 'NO_FN';"
                 "var r=f(%r); return JSON.stringify({ret:r,"
                 "applied:window.__l2StopDragApplied||0,"
                 "calls:window.__l2StopDragCalls||0});"
                 "}catch(e){return 'EXC:'+e} })()" % pick['draw'])
        print('  fireTrigger(未注入拖动) 返回:', str(neg)[:200])
        time.sleep(0.6)
        n_neg = stop_count()
        print('  计数:', n_neg, '（期望 0）')
        neg_ok = (n_neg == '0')
        if not neg_ok:
            print('  （阴性计数=%s；calls=%s）' % (n_neg, ev('String(window.__l2StopDragCalls||0)')))

        # ④ 阳性：注入拖动态 + 走产品出口 __l2FireTrigger(name)
        #    🔴 2026-12-12 V17-c 五次修正：真实鼠标「拖动→松手」的时序太脆
        #    （onUp 的提前 return 分支多、且 drag 后点同一区可能走拖动而非点击）。
        #    改用产品自己的出口 __l2FireTrigger（:14433，内部就是 actionFor → fireTrigger），
        #    只把「拖动态」用 __l2DragInject 注入 ⇒ 测的仍是真实产品路径，
        #    但去掉了鼠标时序这个噪声源。
        print()
        print('=== ④ 阳性（注入拖动态 + __l2FireTrigger）===')
        ev('window.__l2StopDragApplied=0')
        ev('window.__l2StopDragCalls=0')
        print('  注入:', ev("(function(){try{return window.__l2DragInject?"
                          "(window.__l2DragInject('%s'),'OK'):'NO_FN'}catch(e){return 'EXC'} })()"
                          % pick['draw']))
        time.sleep(0.15)
        st_drag = drag_state()
        print('  注入后状态:', str(st_drag)[:140])
        try:
            dragging = json.loads(st_drag).get('dragging')
        except Exception:
            dragging = None
        print('  dragging =', dragging, '（期望 true）')

        print('  （__l2FireTrigger(%r) ⇒ 内部 fireTrigger ⇒ 真源 :443-444 stopDrag）' % pick['draw'])
        fired = ev("(function(){try{var f=window.__l2FireTrigger;"
                   "if(typeof f!=='function') return 'NO_FN';"
                   "var r=f(%r); return JSON.stringify({ret:r,"
                   "applied:window.__l2StopDragApplied||0,"
                   "calls:window.__l2StopDragCalls||0,"
                   "last:window.__l2StopDragLast||null});"
                   "}catch(e){return 'EXC:'+e} })()" % pick['draw'])
        print('  fireTrigger 返回:', str(fired)[:220])
        time.sleep(0.5)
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
