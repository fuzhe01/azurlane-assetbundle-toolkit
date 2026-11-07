#!/usr/bin/env python3
"""只读调查（修正坐标公式）：用页面自己的 `toS` 换算，重测 TouchDrag17。

## 上一版的严重错误
我正向换算写的是 `(Vx+cux/2)*ppu + r.left` —— **漏了 `*scale` 和 `+mdl.x/mdl.y`**。
实测：
```
我算的 screen x = 2393.85   （画布 wrap 宽只有 1049！）
往返误差 dx=52.3 dy=-48.3  ⇒ 链完全不自洽
```
**⇒ 我前几轮所有"点击无反应"的探针，点都在画布外 ⇒ 结论全部不可信。**

## 正确公式（`__costumeScreenOf` 里的 `toS`，页面自己的）
```js
const s = mdl.scale.x;
screen_client_x = r.left + mdl.x + (vx + cux/2)*ppu*s
screen_client_y = r.top  + mdl.y + (cuy/2 - vy)*ppu*s
```

## 本脚本只读
用正确公式定位，验证 `__costumeHit` 与 `__costumeHitV` 是否一致。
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'ro2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ro_td17_fixed'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10146)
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

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2

    mid = [0]

    def ev(expr, t=60):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'只读（修正坐标）：TouchDrag17 各姿态点击有效性（{a.model}）')
    print('=' * 94)

    POSES = ['idle', 'idle9', 'touch_drag1', 'touch_idle14', 'home', 'mail', 'login']

    for pose in POSES:
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 30)
        time.sleep(2.0)
        v = ev("""(()=>{
          const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
          const wrap=document.getElementById('l2wrap');
          const ppu=im.pixelsPerUnit||1;
          const cux=im.width/ppu, cuy=im.height/ppu;
          const s=m.scale? m.scale.x : 1;
          const mx=m.x||0, my=m.y||0;
          const r=wrap.getBoundingClientRect();
          const di=c.getDrawableIndex('TouchDrag17');
          if(di<0) return JSON.stringify({no:'marker missing'});
          let vis=null; try{ vis=!!c.getDrawableDynamicFlagIsVisible(di); }catch(e){}
          let op=null; try{ op=+c.getDrawableOpacity(di); }catch(e){}
          const p=c.getDrawableVertexPositions(di);
          if(!p||p.length<2) return JSON.stringify({vis,op,no:'no vertex'});
          let sx=0,sy=0,n=0;
          for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
          const Vx=sx/n, Vy=sy/n;
          // ★ 正确公式（页面 __costumeScreenOf 的 toS）
          const cx = r.left + mx + (Vx + cux/2)*ppu*s;
          const cy = r.top  + my + (cuy/2 - Vy)*ppu*s;
          const inWrap = cx>=r.left && cx<=r.right && cy>=r.top && cy<=r.bottom;
          const hv=window.__costumeHitV? window.__costumeHitV(Vx,Vy):null;
          const hs=window.__costumeHit? window.__costumeHit(cx,cy):null;
          return JSON.stringify({vis, op:+op.toFixed(3),
            V:{x:+Vx.toFixed(2), y:+Vy.toFixed(2)},
            screen:{x:+cx.toFixed(0), y:+cy.toFixed(0)}, inWrap,
            hitV: hv? (hv.id||hv):null,
            hitScreen: hs? (hs.id||hs):null});
        })()""", 40)
        try:
            j = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            j = {}
        print(f'  {pose:<14} vis={str(j.get("vis")):<6} op={j.get("op"):<5} '
              f'屏幕=({j.get("screen", {}).get("x")},{j.get("screen", {}).get("y")}) '
              f'inWrap={j.get("inWrap")}  hitV={j.get("hitV")}  hitScreen={j.get("hitScreen")}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · hitV 与 hitScreen 一致 ⇒ **判定正常，之前"点不动"是我的坐标错**
  · hitV 有值而 hitScreen null ⇒ 换算仍有问题（但本版已用页面自己的公式）
  · vis=false 的姿态 ⇒ 真源里该区不可点（`renderer.enabled=false` 会被 Raycast 跳过）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())
