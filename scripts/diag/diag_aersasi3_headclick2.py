#!/usr/bin/env python3
"""S470 修正版定向诊断：用 interact_verify 完全相同的坐标换算，看 aersasi_3 点击后到底播什么。

## §469 的错误（必须记录）
```
我的探针用了 `m.toGlobal(new PIXI.Point(pvx*100, -pvy*100))` —— **凭空猜的换算**
⇒ 点击无效 ⇒ `currentGroup` 一直是 '?' ⇒ **那次 [6] 的结论作废**
正确的换算（interact_verify L88-89 / L202）：
  ppu = im.pixelsPerUnit || 1
  cux2 = im.width/ppu ;  cuy2 = im.height/ppu
  global = m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu))
状态出口：`mm.state.currentGroup`（不是我猜的 `__l2State()`）
```

## 本次要回答的两个问题
```
Q1 换算后的点击点，产品的真实四边形判定命中谁？（__L2_HITALL）
Q2 点击后 currentGroup 与 pill 如何变化？
⇒ 若进了 touch_head ⇒ 产品正确，interact_verify 的 12s 轮询有缺陷
⇒ 若一直 idle 且 pill 显示别的部位 ⇒ 产品判定与探针预期不一致（需查产品）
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
    const mm=window.__l2ModelRef?null:null;
    const mgr=(window.__l2ManagerRef&&window.__l2ManagerRef())||null;
    const first=(im.settings.hitAreas||[])[0];
    const hi=core.getDrawableIndex(first.Id);
    const p=core.getDrawableVertexPositions(hi);
    let sx=0,sy=0,n=0;
    for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
    const pvx=sx/n, pvy=sy/n;
    const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
    const wrap=document.getElementById('l2Wrap')||document.querySelector('canvas');
    const rect=(wrap.querySelector&&wrap.querySelector('canvas')||wrap).getBoundingClientRect();
    const cur=()=>{ try{ return mgr? (mgr.state&&mgr.state.currentGroup)||'?' : '?' }catch(e){ return '?'; } };
    const pill=()=>(document.getElementById('l2Hit')||{}).textContent||'';
    const log=[];
    log.push(['t0', cur(), pill()]);
    const e2={bubbles:true,cancelable:true,pointerId:10,button:0,
              clientX:rect.left+g.x, clientY:rect.top+g.y};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2));
    window.dispatchEvent(new PointerEvent('pointerup',e2));
    for(let i=0;i<12;i++){
      await new Promise(r=>setTimeout(r,300));
      log.push(['t'+((i+1)*300), cur(), pill()]);
    }
    return JSON.stringify({
      firstName:first.Name, drawableIndex:hi, nv:n/2,
      pvx:+pvx.toFixed(2), pvy:+pvy.toFixed(2),
      gx:+g.x.toFixed(1), gy:+g.y.toFixed(1),
      clientX:+e2.clientX.toFixed(1), clientY:+e2.clientY.toFixed(1),
      rect:[+rect.left.toFixed(1),+rect.top.toFixed(1),
            +rect.width.toFixed(1),+rect.height.toFixed(1)],
      hitAll_before:(typeof window.__L2_HITALL==='function')? [...new Set(window.__L2_HITALL(pvx,pvy))] : 'no-hook',
      log:log
    },null,1);
  }catch(e){ return 'ERR:'+(e&&e.message||e); }
})()
'''


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_aersasi3_headclick2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's470_%d_%d' % (int(time.time()), os.getpid()))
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
                        '--remote-debugging-port=10931', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10931/json'))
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

    def ev(expr, t=120):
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
                    return 'EXC:' + str(d.get('description') or '')[:150]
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
    print('S470 aersasi_3 点击后行为（正确坐标换算）')
    print('=' * 76)
    # 先找 manager 出口
    print('\n[0] manager 出口探测')
    print(' ', ev("(()=>{try{var out={};"
           "['__l2ManagerRef','__l2ModelRef','__l2State','__l2MM'].forEach(function(n){"
           "out[n]=typeof window[n];});return JSON.stringify(out);}"
           "catch(e){return 'ERR';}})()", 25))
    print('\n[1] 点击 + 逐 300ms 记录')
    print(' ', ev(PROBE, 90))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())