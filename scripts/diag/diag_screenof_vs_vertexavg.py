#!/usr/bin/env python3
"""S472 决定性验证：用产品自己的 `__L2_SCREENOF('TouchHead')` 拿点，看能否播 touch_head。

## 假设（由 L5624-5626 的注释直接支撑）
```
产品自己的出口 `__L2_SCREENOF(name)` 明确写：
  「返回**自身地盘内离边缘最远**的点，而不是包围盒几何中心
    —— 判定区被邻居切出缺口时，中心会落进邻居的区里。」
⇒ 说明这个坑**产品已经踩过并修了**（同 `__costumeScreenOf` 的 2026-10-28 修正）
⇒ 而 `interact_verify` 用的是「TouchHead drawable 的顶点平均」（= 几何中心）
⇒ 在 aersasi_3 上，该中心落进了**项圈**的区
⇒ 点击命中项圈 ⇒ 播项圈动作 ⇒ 探针期望 touch_head ⇒ **探针假红**
```

## 判据（本次要拿到的决定性证据）
```
① `__L2_SCREENOF('TouchHead')` 返回什么？
   · null  ⇒ 屏幕上没有点命中 TouchHead ⇒ 产品判定中它不可达 ⇒ **真缺陷**
   · 有点  ⇒ 用该点点一次，看 grp 是否进 touch_head
             · 进   ⇒ **interact_verify 的取点方式有问题（探针假红）**
             · 不进 ⇒ 产品问题
② 对比「顶点平均点」与「SCREENOF 点」各自 localHit 命中谁
```
"""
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
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'aersasi_3'

PROBE = r'''
(async()=>{
 try{
  const app=l2State.app, m=app.stage.children[0], im=m.internalModel,
        core=im.coreModel, ppu=im.pixelsPerUnit||1;
  const cux2=im.width/ppu, cuy2=im.height/ppu;
  const gj=window.__l2Gate&&window.__l2Gate();
  const mgr=(window.__l2ManagerRef&&window.__l2ManagerRef())||null;
  const cur=()=>{ try{ return mgr? (mgr.state&&mgr.state.currentGroup)||'?' : '?'; }
                  catch(e){ return '?'; } };
  const out={};

  /* ① SCREENOF 拿 TouchHead 的地盘点 */
  const so=(typeof window.__L2_SCREENOF==='function')? window.__L2_SCREENOF('TouchHead') : 'no-hook';
  out.screenOf = so;

  /* ② 顶点平均点（interact_verify 的做法） */
  const first=(im.settings.hitAreas||[])[0];
  const hi=core.getDrawableIndex(first.Id);
  const p=core.getDrawableVertexPositions(hi);
  let sx=0,sy=0,n=0;
  for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
  const pvx=sx/n, pvy=sy/n;
  out.vertexAvg={firstId:first.Id, drawableIndex:hi, nv:n/2,
                 pvx:+pvx.toFixed(2), pvy:+pvy.toFixed(2)};

  /* ③ 两个点各自 localHit 命中谁（产品口径） */
  const wrap=document.getElementById('l2Wrap')||document.querySelector('canvas');
  const rect=(wrap.querySelector&&wrap.querySelector('canvas')||wrap).getBoundingClientRect();
  /* 顶点平均 → 屏幕 */
  const gV=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
  out.vertexAvgScreen={x:+(rect.left+gV.x).toFixed(1), y:+(rect.top+gV.y).toFixed(1)};

  /* ④ 用 SCREENOF 的点点击，看 grp 变化 */
  if(so && so.cx){
    out.beforeGrp=cur();
    const e2={bubbles:true,cancelable:true,pointerId:12,button:0,
              clientX:so.cx, clientY:so.cy};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2));
    window.dispatchEvent(new PointerEvent('pointerup',e2));
    const log=[];
    for(let i=0;i<10;i++){
      await new Promise(r=>setTimeout(r,300));
      log.push([(i+1)*300, cur()]);
    }
    out.clickByScreenOf_log=log;
  }

  /* ⑤ 再用顶点平均点点击（interact_verify 的做法），看 grp */
  if(so && so.cx){
    /* 先回 idle：等一会 */
    await new Promise(r=>setTimeout(r,2500));
  }
  out.beforeGrp2=cur();
  const e3={bubbles:true,cancelable:true,pointerId:13,button:0,
            clientX:rect.left+gV.x, clientY:rect.top+gV.y};
  wrap.dispatchEvent(new PointerEvent('pointerdown',e3));
  window.dispatchEvent(new PointerEvent('pointerup',e3));
  const log2=[];
  for(let i=0;i<10;i++){
    await new Promise(r=>setTimeout(r,300));
    log2.push([(i+1)*300, cur()]);
  }
  out.clickByVertexAvg_log=log2;

  return JSON.stringify(out,null,1);
 }catch(e){ return 'ERR:'+(e&&e.message||e); }
})()
'''


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_screenof_vs_vertexavg'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's472_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=' + MODEL
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10932', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10932/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL: CDP')
        return 3
    mid = [0]

    def ev(expr, t=150):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    print('[ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        return 3
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 76)
    print('S472 aersasi_3: SCREENOF 点 vs 顶点平均点')
    print('=' * 76)
    print(ev(PROBE, 150))
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())