#!/usr/bin/env python3
"""只读：#2 的真答案 —— idle9 下 TouchDrag17 标记件 vis=false，真源会不会跳过它？

## 已知（`ro_td17_fixed.py`，坐标已修正）
```
idle/idle14/home/mail/login : vis=true  → hitScreen=ShoseOff  ✅ 判定正常
idle9 / touch_drag1         : vis=false → hitScreen=None
```
**⇒ 判定逻辑本身没错，`idle9` 下命不中是因为标记件此刻不可见。**

## 这一步要回答的是：**这是不是真源行为？**
- 真源 `CubismRaycaster.Raycast` 的跳过判据是 `renderer.enabled == false`
- `Live2dChar.UpdateVisibility` 里 `renderer.enabled = (flags & bit16) != 0`
⇒ 若 `idle9` 下该 renderer 的 `enabled=false`，**真源也不会命中** ⇒ 不是我们的 bug。

## 本脚本只读：查 idle9 下这些件的可见标志与真源的对应关系
```
1) TouchDrag17 的 DynamicFlagIsVisible / opacity
2) 同姿态下 Stock1/Stock2 的标记件（TouchDrag15/16）状态 —— 用户说它们的条件判定是对的
3) 若 15/16 也 vis=false 而它们"点了有反应"，说明差异不在 vis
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'ro3')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

MARKERS = [('TouchDrag15', 'Stock1'), ('TouchDrag16', 'Stock2'), ('TouchDrag17', 'ShoseOff')]
POSES = ['idle9', 'idle', 'touch_drag1']


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ro_marker_vis'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10148)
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
    print(f'只读：三个鞋/丝袜标记件在各姿态的可见性（{a.model}）')
    print('=' * 94)

    for pose in POSES:
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 30)
        time.sleep(2.2)
        print(f'\n【{pose}】')
        for marker, param in MARKERS:
            v = ev("""(()=>{
              const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
              const di=c.getDrawableIndex(%s);
              if(di<0) return JSON.stringify({no:'missing'});
              let vis=null; try{ vis=!!c.getDrawableDynamicFlagIsVisible(di); }catch(e){}
              let op=null; try{ op=+c.getDrawableOpacity(di); }catch(e){}
              const p=c.getDrawableVertexPositions(di);
              let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
              if(p&&p.length) for(let k=0;k+1<p.length;k+=2){
                if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
                if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1]; }
              // 热区里该参数此刻的盒
              const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
              const b=bs.find(o=>o.id===%s);
              return JSON.stringify({marker:%s, vis, op:+op.toFixed(2),
                markerBox:[+x0.toFixed(1),+y0.toFixed(1),+x1.toFixed(1),+y1.toFixed(1)],
                hotNVis: b? b.nVis:null, hotPartsN: b? b.partsN:null,
                hotBox: b? [+b.box.x0.toFixed(1),+b.box.y0.toFixed(1),
                            +b.box.x1.toFixed(1),+b.box.y1.toFixed(1)]:null});
            })()""" % (json.dumps(marker), json.dumps(param), json.dumps(marker)), 35)
            try:
                j = json.loads(v) if isinstance(v, str) else {}
            except Exception:
                j = {}
            print(f'  {marker:<14}→{param:<10} vis={str(j.get("vis")):<6} op={j.get("op"):<5} '
                  f'标记件盒={j.get("markerBox")}  热区 nVis={j.get("hotNVis")} '
                  f'partsN={j.get("hotPartsN")}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · 若 idle9 下三个标记件**都** vis=false ⇒ 真源也不会命中它们 ⇒ 不是我们的 bug
  · 若 15/16 vis=true 而 17 vis=false ⇒ **17 确实有差异**，要继续查为什么
  · 用户说「15/16 有条件关系是对的」⇒ 说明那两个区的行为（含被移出画布）是期望的''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())
