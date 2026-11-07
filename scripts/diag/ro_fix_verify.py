#!/usr/bin/env python3
"""只读：核实修复后三区的热区盒与命中（idle9）。

## 判据
```
若 ShoseOff 的 box 不再是 [0,0,1,1]（而是 [5.6,-1.1,8.9,1.7] 那一小片）⇒ 标记件几何生效
再在该盒中心点击 ⇒ __costumeHit 应返回 ShoseOff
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
PREF = os.path.join(ROOT, '.diag', 'fixv')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ro_fix_verify'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle9')
    ap.add_argument('--port', type=int, default=10158)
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
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'修复核实：{a.pose} 下三区热区盒（{a.model}）')
    print('=' * 94)

    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(3.0)
    ev("(()=>{ try{ window.__costumeGeoByModel=Object.create(null); }catch(e){} return 1; })()", 20)

    v = ev("""(()=>{
      const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
      const pick=['Stock1','Stock2','ShoseOff'];
      return JSON.stringify(bs.filter(o=>pick.includes(o.id)).map(o=>({
        id:o.id, box:[+o.box.x0.toFixed(2),+o.box.y0.toFixed(2),
                     +o.box.x1.toFixed(2),+o.box.y1.toFixed(2)],
        w:+(o.box.x1-o.box.x0).toFixed(2), h:+(o.box.y1-o.box.y0).toFixed(2),
        nVis:o.nVis, n:o.n, partsN:o.partsN})));
    })()""", 35)
    print(f'\n【① 三区盒】')
    try:
        arr = json.loads(v) if isinstance(v, str) else []
    except Exception:
        arr = []
    for o in arr:
        print(f'  {o["id"]:<10} box={o["box"]}  {o["w"]}×{o["h"]}  nVis={o["nVis"]} partsN={o["partsN"]}')

    print(f'\n【② 各盒中心 → 命中】')
    for o in arr:
        cxv = (o['box'][0] + o['box'][2]) / 2
        cyv = (o['box'][1] + o['box'][3]) / 2
        hit = ev("""(()=>{
          const h=window.__costumeHitV? window.__costumeHitV(%s,%s):null;
          return JSON.stringify({hit: h? (h.id||h):null});
        })()""" % (cxv, cyv), 25)
        print(f'  {o["id"]:<10} V中心=({cxv:.2f},{cyv:.2f}) → {hit}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · ShoseOff 盒应为 [5.6,-1.1,8.9,1.7] 一类的小片（标记件几何），**不是 [0,0,1,1]**
  · 盒中心 V 直判应返回 ShoseOff
  · TouchDrag16 那件顶点是残值(-404) ⇒ 它的盒应**被剔除**（退化兜底），符合用户说的"被移出画布"''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())
