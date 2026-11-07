#!/usr/bin/env python3
"""S481 判定 `aersasi_3/TouchHead` 的装扮重叠：是产品设计行为还是缺陷？

## 用产品自己的出口取证（不改探针 JS，只读取）
```
`window.__costumeHitV(vx,vy)` = V 空间直判（index.html L6290）
  源码注释：「避免探针自己复算一份几何（复算版与产品不一致就会自证）」
  ⇒ 命中返回对象（含 id），未命中 null
```

## 判据
```
① `__costumeHitV(pvx,pvy)` 命中吗？
   · 命中 ⇒ 该点确实同时属于装扮热区 ⇒ 产品按设计走装扮 ⇒ **判据本身不成立**
   · 未命中 ⇒ 那产品点击命中项圈就是**真缺陷**
② 对照：另外 5 个样本的同位置点应当 **null**（阴性对照）
```
"""
import io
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

PROBE = r'''
(()=>{
 try{
  const app=l2State.app, m=app.stage.children[0], im=m.internalModel, core=im.coreModel;
  const first=(im.settings.hitAreas||[])[0];
  const hi=core.getDrawableIndex(first.Id);
  const out={model:(window.__skKey||''), firstId:first.Id, hi:hi};
  if(hi<0){ out.err='no-drawable'; return JSON.stringify(out); }
  const p=core.getDrawableVertexPositions(hi);
  let sx=0,sy=0,n=0;
  for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
  const pvx=sx/n, pvy=sy/n;
  out.nv=n/2; out.pvx=+pvx.toFixed(2); out.pvy=+pvy.toFixed(2);
  /* ★ 产品出口：该 V 点命中哪个装扮参数 */
  out.costumeHit = (typeof window.__costumeHitV==='function')
      ? (function(){ const r=window.__costumeHitV(pvx,pvy);
                     return r? {id:r.id,label:r.label,prio:r.prio} : null; })()
      : 'missing:__costumeHitV';
  /* 该点的动作区候选 */
  out.hitAll = (typeof window.__L2_HITALL==='function')
      ? [...new Set(window.__L2_HITALL(pvx,pvy))] : 'missing';
  /* idle 组清单（产品出口） */
  out.idleSetLen = (typeof window.__l2IdleSet==='function')
      ? (window.__l2IdleSet()||[]).length : 'missing';
  return JSON.stringify(out);
 }catch(e){ return 'ERR:'+(e&&e.message||e); }
})()
'''


def one(model, port):
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's481_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(0.8)

    u = URL + '?ship=' + model
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return 'FAIL:CDP'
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
                    return 'EXC:' + str(d.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    if not ok:
        ws.close()
        return 'FAIL:not-ready'
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)
    r = ev(PROBE, 60)
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(0.6)
    return r


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_costume_overlap'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    models = ['aersasi_3', 'benningdun_2', 'aersasi_2', 'antu_2', 'ougen_8']
    print('=' * 78)
    print('S481 costume overlap check via __costumeHitV (product outlet)')
    print('=' * 78)
    rows = []
    for i, m in enumerate(models):
        r = one(m, 10940 + i * 2)
        print('\n--- %s ---' % m)
        print(r)
        rows.append((m, r))
    print('')
    print('=' * 78)
    print('判定：aersasi_3 的 costumeHit 非 null ⇒ 该点同时属于装扮热区')
    print('      ⇒ 「期望播 touch_head」这条判据本身不成立（产品按设计走装扮）')
    print('      ⇒ 另外 5 个样本 costumeHit 应为 null（阴性对照）')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())