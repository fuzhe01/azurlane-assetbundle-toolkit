#!/usr/bin/env python3
"""诊断：页面里 sk.key 是否等于 ship_l2d_map 的键名。"""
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
PREF = os.path.join(ROOT, '.diag', 'skd')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='adaerbote_3')
    ap.add_argument('--port', type=int, default=9918)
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
                        '--window-size=1400,950',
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

    def ev(expr, t=40, awaitP=False):
        mid[0] += 1
        params = {'expression': expr, 'returnByValue': True}
        if awaitP:
            params['awaitPromise'] = True
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate', 'params': params}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return '__EXC:' + str(r['exceptionDetails'])[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 84)
    print(f'sk.key 诊断（URL ?ship={a.model}）')
    print('=' * 84)

    # 页面里 sk 是 renderLive2D 的参数，闭包内。但 GALLERY.ships 可查
    v = ev(f"""(()=>{{
      const out={{}};
      out.hasGALLERY = typeof window.GALLERY;
      if(window.GALLERY && window.GALLERY.ships){{
        out.nShips = window.GALLERY.ships.length;
        const hit=[];
        for(const s of window.GALLERY.ships){{
          for(const k of (s.skins||[])){{
            if(String(k.key).indexOf('adaerbote')>=0 || String(k.key)==='{a.model}')
              hit.push({{ship:s.id, shipName:s.name, key:k.key, isL2D:(s.live2dSkins||[]).includes(k.key)}});
          }}
        }}
        out.hit = hit.slice(0,8);
      }}
      return JSON.stringify(out);
    }})()""", 20)
    print(f'\n【1】{v}')

    # 用 fetch 看有哪些键
    v2 = ev("""fetch('./ship_l2d_map.json').then(r=>r.json()).then(d=>{
      const ks=Object.keys(d);
      const hit=ks.filter(k=>k.indexOf('adaerbote')>=0);
      return JSON.stringify({total:ks.length, adaerboteKeys:hit});
    })""", 40, awaitP=True)
    print(f'\n【2】ship_l2d_map 里的键: {v2}')

    print('\n' + '=' * 84)
    print('【判读】')
    print('=' * 84)
    print('''  · 若 [1] 的 hit 里 key 与 [2] 的 adaerboteKeys 一致 ⇒ sk.key 正常，问题在缓存加载
  · 若不收起一致 ⇒ **sk.key 与 map 键名不同** ⇒ KEY2ROWS_CACHE[sk.key] 恒为空''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
