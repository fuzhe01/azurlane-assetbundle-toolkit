#!/usr/bin/env python3
"""S473 最精简判据：`__L2_SCREENOF('TouchHead')` 到底返回什么。

## 为什么只问这一件事
```
产品 L5624-5626 的注释就是答案的钥匙：
  「返回**自身地盘内离边缘最远**的点，而不是包围盒几何中心
    —— 判定区被邻居切出缺口时，中心会落进邻居的区里。」
⇒ 若 `__L2_SCREENOF('TouchHead')` 返回**有点** ⇒ TouchHead 在屏幕上是可命中的
   ⇒ interact_verify 用「顶点平均」取点 ⇒ 落进邻居 ⇒ **探针假红**
⇒ 若返回 **null** ⇒ 屏幕上没有点命中 TouchHead ⇒ **真缺陷**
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
  const out={};
  out.hasScreenOf = typeof window.__L2_SCREENOF;
  out.hasLocalHit = typeof window.__L2_localHit;
  out.hasP2V = typeof window.__l2P2V;
  /* 逐个名字试 SCREENOF */
  const names=['TouchHead','TouchBody','TouchSpecial','TouchDrag1'];
  out.screenOf={};
  if(typeof window.__L2_SCREENOF==='function'){
    for(const nm of names){
      try{ const r=window.__L2_SCREENOF(nm);
           out.screenOf[nm]= r? {n:r.n,cx:r.cx,cy:r.cy,edge:r.edge} : null; }
      catch(e){ out.screenOf[nm]='ERR:'+e.message; }
    }
  }
  /* 顶点平均点（interact_verify 的做法） */
  const app=l2State.app, m=app.stage.children[0], im=m.internalModel,
        core=im.coreModel, ppu=im.pixelsPerUnit||1;
  const cux2=im.width/ppu, cuy2=im.height/ppu;
  const first=(im.settings.hitAreas||[])[0];
  const hi=core.getDrawableIndex(first.Id);
  const p=core.getDrawableVertexPositions(hi);
  let sx=0,sy=0,n=0;
  for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
  const pvx=sx/n, pvy=sy/n;
  const gv=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
  const wrap=document.getElementById('l2Wrap')||document.querySelector('canvas');
  const rect=(wrap.querySelector&&wrap.querySelector('canvas')||wrap).getBoundingClientRect();
  out.vertexAvg={firstId:first.Id,hi:hi,nv:n/2,pvx:+pvx.toFixed(2),pvy:+pvy.toFixed(2)};
  out.vertexAvgScreen={x:+(rect.left+gv.x).toFixed(1),y:+(rect.top+gv.y).toFixed(1)};
  /* 问产品：该 V 点在 hitAll 里是谁 */
  out.hitAllAtVertexAvg=(typeof window.__L2_HITALL==='function')
      ? [...new Set(window.__L2_HITALL(pvx,pvy))] : 'no-hook';
  out.hitSingleAtVertexAvg=(typeof window.__L2_HIT==='function')
      ? window.__L2_HIT(pvx,pvy) : 'no-hook';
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
    if probe_guard and not probe_guard.acquire('diag_screenof_only'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's473_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=aersasi_3'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10933', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10933/json'))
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

    r = ev(PROBE, 150)
    io.open(os.path.join(ROOT, '.diag', 's473.json'), 'w',
            encoding='utf-8').write(str(r))
    print('')
    print('=' * 76)
    print('S473 __L2_SCREENOF(TouchHead) 判据')
    print('=' * 76)
    print(r)
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())