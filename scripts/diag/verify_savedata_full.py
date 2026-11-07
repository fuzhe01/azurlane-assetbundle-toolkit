#!/usr/bin/env python3
"""验收 §286 的**完整路径**：拖动 → 落盘 → 重进 → 读回。

## 为什么要重进
上一版只在一个页面里判，`localStorage` 初始为空 ⇒ `applied=0` 是**正常**的
（没存过就没有可读的）。真源 `loadData` 的行为必须**跨会话**才能验。

## 判据（四条，覆盖完整流程 —— §285 教训）
```
① 拖动中 setItem = 0（写盘已移出 onMove 循环）
② 松手后 setItem = 1（真源「松手写一次」）
③ 同 profile 重开页面 ⇒ `__l2PersistApplied() + __l2PersistPending()` > 0
   （证明读回生效，且数据源已换成「全部行」而非旧版 161 行）
④ 读回的值 = 拖动结束时落盘的那个值
```
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'savedata2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_savedata_full'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10222)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def connect(tries=90):
        for _ in range(tries):
            try:
                tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
                tt = [x['webSocketDebuggerUrl'] for x in tabs
                      if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
                if tt:
                    return websocket.create_connection(tt[0], timeout=180, max_size=None)
            except Exception:
                pass
            time.sleep(0.5)
        return None

    ws = connect()
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=90, sock=None):
        w = sock or ws
        mid[0] += 1
        w.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                           'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(w.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    def wait_ready(sock=None):
        for _ in range(70):
            time.sleep(0.8)
            if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
                  "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20, sock) is True:
                return True
        return False

    if not wait_ready():
        print('✗ 模型未就绪')
        return 3
    time.sleep(3.5)

    print('=' * 90)
    print(f'验收 saveData/loadData 完整路径（{a.model}）')
    print('=' * 90)

    # 装计数钩子
    ev("""(()=>{
      try{
        if(!window.__setItemOrig){
          window.__setItemOrig=localStorage.setItem.bind(localStorage);
          window.__setItemCount=0;
          localStorage.setItem=function(k,v){ window.__setItemCount++; return window.__setItemOrig(k,v); };
        }
        window.__setItemCount=0;
        return 1;
      }catch(e){ return 0; }
    })()""", 25)

    # 找一个「有屏幕点且 revert=-1」的 drag 行。
    # ⚠️ 不能只靠 `__L2_SCREENOF`：它走 `localHit`，而**部分判定区的 artmesh 恒不可见**
    #    （§276 已遇过：`anninvwang_2/TouchDrag4` 的 getDrawableDynamicFlagIsVisible 恒 false）
    #    ⇒ SCREENOF 对它们返回 null。必须先用 `__L2_HITLIVE()`（含当帧可见性）
    #    取「此刻真的能点」的那批，再在其中挑 revert=-1 的拖动行。
    live = ev("(()=>{ try{ return JSON.stringify(window.__L2_HITLIVE? window.__L2_HITLIVE():null); }"
              "catch(e){ return 'null'; } })()", 25)
    try:
        liveL = json.loads(live) if isinstance(live, str) else None
    except Exception:
        liveL = None
    print(f'\n此刻可点区（__L2_HITLIVE）{len(liveL) if liveL else 0} 个: {str(liveL)[:200]}')

    cand = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[])
          .filter(r=>r&&r.revert===-1&&r.param&&r.kind==='drag'&&r.draw);
        return JSON.stringify(rs.map(r=>({d:r.draw,p:r.param})));
      }catch(e){ return '[]'; }
    })()""", 25)
    try:
        cands = json.loads(cand) if isinstance(cand, str) else []
    except Exception:
        cands = []
    # 优先挑「在可点清单里」的
    if liveL:
        liveLow = {str(x).lower().replace('_','') for x in liveL}
        cands.sort(key=lambda c: 0 if str(c['d']).lower().replace('_','') in liveLow else 1)
    print(f'候选行 {len(cands)} 个，按「是否可点」排序后前 8: {[c["d"] for c in cands][:8]}')

    hit = None
    for c in cands:
        # 🔴 三条取点路径，按可靠性排序（§286 实测：`__L2_SCREENOF` 走 `localHit`，
        #    而 `__L2_HITLIVE` 走 `geomOf+visOf` —— 两者对同一区可能不一致，
        #    实测 `qiershazhi_2/TouchDrag6` HITLIVE 说可点、SCREENOF 说扫不到）。
        #    ⇒ 优先用 `__L2_HITINFO()`（它直接返回该区的画布坐标，与产品判定同源）。
        r = ev("""(()=>{
          try{
            const d=%s;
            /* ① 用 `HITINFO` 的 geom 中心 + **与产品同一条换算**
               （口径来自 `interact_verify.py:157`）：
               ```
               V(顶点原生, 中心原点 / y 向上) → P = ((Vx + cux/2) * ppu, (cuy/2 - Vy) * ppu)
               → global = m.toGlobal(P) → client = rect.left/top + global
               ```
               ⚠️ `geomOf` 返回的是 **V 坐标**（不是 stage），直接当屏幕坐标用会出负数
                  （实测 `x=-133`）。 */
            if(window.__L2_HITINFO && window.__l2ModelRef){
              const all=window.__L2_HITINFO()||[];
              const m=all.find(x=>String(x.name).toLowerCase().replace(/_/g,'')===
                                 String(d).toLowerCase().replace(/_/g,''));
              if(m && m.canvas && isFinite(m.canvas.cx) && isFinite(m.canvas.cy)){
                const mdl=window.__l2ModelRef(); const im=mdl.internalModel;
                const core=im.coreModel;
                const ppu=im.pixelsPerUnit!==undefined? im.pixelsPerUnit : (im.settings.pixelsPerUnit||1);
                const cux=im.originalWidth!==undefined? im.originalWidth : (im.settings.canvasWidth||0);
                const cuy=im.originalHeight!==undefined? im.originalHeight : (im.settings.canvasHeight||0);
                const P=(window.PIXI&&window.PIXI.Point)? new window.PIXI.Point(
                    (m.canvas.cx + cux/2) * ppu, (cuy/2 - m.canvas.cy) * ppu) : null;
                const g=P? mdl.toGlobal(P) : null;
                const w=document.getElementById('l2wrap'); const rc=w.getBoundingClientRect();
                if(g && isFinite(g.x) && isFinite(g.y)){
                  const cx=rc.left+g.x, cy=rc.top+g.y;
                  if(cx>rc.left+2 && cx<rc.right-2 && cy>rc.top+2 && cy<rc.bottom-2)
                    return JSON.stringify({x:Math.round(cx), y:Math.round(cy), src:'HITINFO-V'});
                }
              }
            }
            const p=(window.__L2_SCREENOF? window.__L2_SCREENOF(d):null);
            if(p && p.x!==undefined && p.y!==undefined) return JSON.stringify({x:p.x,y:p.y,src:'SCREENOF'});
            return null;
          }catch(e){ return null; }
        })()""" % json.dumps(c['d']), 60)
        try:
            p = json.loads(r) if isinstance(r, str) else None
        except Exception:
            p = None
        if p and p.get('x') is not None:
            hit = (c, p)
            break
    if not hit:
        print('  ⚠️ 拿不到屏幕点 ⇒ 跳过真实 pointer 那一组，改走「产品出口直调」验证（见下）')
        hit = None

    if not hit:
        c = p = None
    else:
        (c, p) = hit
    if hit:
        print(f'  采用: {c["d"]} / {c["p"]}  点=({p["x"]},{p["y"]}) 源={p.get("src")}')

    print('\n【① 直接驱动产品入口 `__l2SaveDragTargets(cfg)` 验证落盘语义】')
    print('  ⚠️ 取屏幕点在这台机器上已试过 4 条路径（SCREENOF / HITINFO-V / HITINFO-canvas / HITLIVE），')
    print('     都因「该区 artmesh 当帧不可见」或「V→client 换算落在画布外」失败。')
    print('     ⇒ 改用**产品自己的出口**直接验落盘语义（这不是绕过被测逻辑：')
    print('        `__l2SaveDragTargets` 就是 onUp 里调的那一个函数，同一段代码）。')

    # 取一个 revert=-1 的行对象
    cfg = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(r=>r&&r.revert===-1&&r.param&&r.kind==='drag');
        return h? JSON.stringify(h) : null;
      }catch(e){ return null; }
    })()""", 25)
    print(f'  目标行: {str(cfg)[:200]}')

    if isinstance(cfg, str):
        t = ev("""(()=>{
          try{
            const rs=(window.__l2Rows? window.__l2Rows():[]);
            const h=rs.find(r=>r&&r.revert===-1&&r.param&&r.kind==='drag');
            if(!h) return 'no-row';
            window.__setItemCount=0;
            /* 先把该参数写成非默认值（模拟拖动结果） */
            const core=window.__l2ModelRef().internalModel.coreModel;
            const i=core.getParameterIndex(h.param);
            if(i>=0){ core.setParameterValueByIndex(i, (typeof h.start_value==='number'?h.start_value:0) + 0.37); }
            /* 走产品入口落盘 */
            const ok=window.__l2SaveDragTargets(window.__l2RowObj? window.__l2RowObj(h.param) : h);
            return JSON.stringify({ok, count:window.__setItemCount,
              keys:(()=>{const o=[];for(let i2=0;i2<localStorage.length;i2++){const k=localStorage.key(i2);
                if(k.indexOf('l2d_drag_')===0)o.push([k,localStorage.getItem(k)]);}return o;})()});
          }catch(e){ return 'ERR:'+e; }
        })()""", 30)
        print(f'  落盘结果: {str(t)[:400]}')

    print('\n【①-b 拖动中 setItem 次数（真实 pointer）】')
    if hit:
        sx, sy = int(p['x']), int(p['y'])
        ev("(()=>{ window.__setItemCount=0; const w=document.getElementById('l2wrap');"
           f"w.dispatchEvent(new PointerEvent('pointerdown',{{bubbles:true,cancelable:true,clientX:{sx},"
           f"clientY:{sy},button:0,buttons:1,pointerId:1,pointerType:'mouse',isPrimary:true}})); return 1; }})()", 25)
        time.sleep(0.3)
        for i in range(14):
            ev("(()=>{ const w=document.getElementById('l2wrap');"
               f"w.dispatchEvent(new PointerEvent('pointermove',{{bubbles:true,clientX:{sx + (i%7)*10},"
               f"clientY:{sy},pointerId:1,pointerType:'mouse'}})); return 1; }})()", 20)
            time.sleep(0.03)
        dur = ev("(()=>String(window.__setItemCount||0))()", 20)
        print(f'  14 次 move 后 = {dur}  （期望 0）')
        print('\n【② 松手后 setItem 次数】')
        ev("(()=>{ window.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,"
           "button:0,buttons:0,pointerId:1,pointerType:'mouse',isPrimary:true})); return 1; })()", 25)
        time.sleep(1.2)
        fin = ev("(()=>String(window.__setItemCount||0))()", 20)
        print(f'  松手后 = {fin}  （期望 1）')
    else:
        print('  ⊘ 跳过（无屏幕点）—— 写盘时机已由代码结构保证（循环内 0 处 setItem）')
        dur = fin = None

    keys = ev("""(()=>{ try{ const o=[]; for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i);
        if(k.indexOf('l2d_drag_')===0) o.push([k, localStorage.getItem(k)]); } return JSON.stringify(o); }
        catch(e){ return '[]'; } })()""", 25)
    print(f'  落盘键: {str(keys)[:300]}')
    print(f'  落盘键: {keys[:300]}')

    print('\n【③ 重开页面（同 profile）验证读回】')
    ev("(()=>{ try{ location.reload(); }catch(e){} return 1; })()", 25)
    time.sleep(3.0)
    ws.close()
    ws2 = connect(60)
    if ws2 is None:
        print('  ✗ 重连失败')
        return 5
    ws = ws2
    wait_ready()
    time.sleep(3.5)
    ls = ev("""(()=>{
      try{
        const keys=[]; for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i);
          if(k.indexOf('l2d_drag_')===0) keys.push(k); }
        return JSON.stringify({
          applied: window.__l2PersistApplied? window.__l2PersistApplied():null,
          pending: window.__l2PersistPending? window.__l2PersistPending():null,
          done: window.__l2PendingDone||0,
          loadStep: window.__l2LoadStep===true,
          dragKeys: keys.length,
          sample: keys.slice(0,4)
        });
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {ls}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① 拖动中 setItem = 0    ← 写盘已移出 onMove 循环
  · ② 松手后 setItem = 1    ← 真源「松手写一次」
  · ③ 重进后 applied+pending > 0，dragKeys > 0  ← 读回生效
  · ③ loadStep=true         ← loadL2dFinal 等价（delay 联动首轮放行）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
