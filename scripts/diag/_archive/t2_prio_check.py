#!/usr/bin/env python3
"""核对真源顺序是否真的接进热区 prio，以及命中时选的是哪个。"""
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
PREF = os.path.join(ROOT, '.diag', 'prio')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10036)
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
                        '--window-size=1200,800',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=40):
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
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 88)
    print(f'prio 接线核对（{a.model}）')
    print('=' * 88)

    print(f'\n【① RAYCAST_ORDER 是否加载】')
    v = ev("""(()=>{
      const ro=window.__raycastOrder||null;
      const out={loaded:!!ro};
      if(ro){
        const m=ro['ougen_8']||null;
        out.hasModel=!!m;
        out.areaN=m?Object.keys(m).length:0;
        if(m) out.sample={TouchDrag17:m['TouchDrag17'], TouchDrag1:m['TouchDrag1'],
                          Stock1:m['Stock1'], ShoseOff:m['ShoseOff'], Stock2:m['Stock2']};
      }
      return JSON.stringify(out);
    })()""", 25)
    print(f'  {v}')

    print(f'\n【② 热区 prio 是否接上（先清几何缓存强制重建）】')
    ev("(()=>{ try{ window.__costumeGeoByModel=Object.create(null); }catch(e){} return 1; })()", 20)
    v2 = ev("""(()=>{
      const bs=window.__l2CostumeBoxes?window.__l2CostumeBoxes():[];
      const pick=['ShoseOff','Stock1','Stock2'];
      return JSON.stringify(bs.filter(o=>pick.includes(o.id))
        .map(o=>({id:o.id, prio:o.prio, _i:o._i, zOrd:o.zOrd, area:+(o.area||0).toFixed(2)})));
    })()""", 30)
    print(f'  {v2}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    try:
        j1 = json.loads(v) if isinstance(v, str) else {}
        j2 = json.loads(v2) if isinstance(v2, str) else []
    except Exception:
        j1, j2 = {}, []
    print(f'  RAYCAST_ORDER loaded={j1.get("loaded")}  hasModel={j1.get("hasModel")}  areaN={j1.get("areaN")}')
    if j1.get('sample'):
        print(f'  真源序: {j1.get("sample")}')
    for o in (j2 if isinstance(j2, list) else []):
        print(f'  热区 {o.get("id"):<10} prio={o.get("prio")} _i={o.get("_i")} zOrd={o.get("zOrd")}')
    print()
    print('  ⇒ 若 prio 全 0 ⇒ RAYCAST_ORDER 没加载进 buildCosGeo（可能是缓存了旧的）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
