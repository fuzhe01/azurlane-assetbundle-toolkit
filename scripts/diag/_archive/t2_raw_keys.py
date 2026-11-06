#!/usr/bin/env python3
"""直接看 `buildCosGeo` 产物的**原始键**，判断 prio/parts 为什么丢失。"""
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
PREF = os.path.join(ROOT, '.diag', 'rawbox')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10044)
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 88)
    print(f'原始键检查（{a.model}）')
    print('=' * 88)

    ev("(()=>{ try{ window.__costumeGeoByModel=Object.create(null); }catch(e){} return 1; })()", 20)

    v = ev("""(()=>{
      const bs = window.__l2CostumeBoxes? window.__l2CostumeBoxes():[];
      if(!bs||!bs.length) return JSON.stringify({empty:true});
      const first = bs[0];
      const keys = [];
      for(const k in first) keys.push(k);
      return JSON.stringify({
        n: bs.length,
        firstId: first.id,
        keys,                       // ★ 原始键名，不用 stringify 逐字段
        hasPrio: 'prio' in first,
        hasParts: 'parts' in first,
        partsLen: Array.isArray(first.parts)? first.parts.length : null,
        prioVal: first.prio,
        _iVal: first._i,
        zOrdVal: first.zOrd,
      });
    })()""", 40)
    print(f'\n  {str(v)[:700]}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}
    print(f'  热区数 {j.get("n")}  首个 id={j.get("firstId")}')
    print(f'  真实键名: {j.get("keys")}')
    print(f'  hasPrio={j.get("hasPrio")}  prioVal={j.get("prioVal")}')
    print(f'  hasParts={j.get("hasParts")}  partsLen={j.get("partsLen")}')
    print()
    if j.get('keys') and 'prio' not in (j.get('keys') or []):
        print('  ⇒ **buildCosGeo 的产物里根本没有 prio 键** ⇒ 页面跑的是旧代码')
        print('     （虽然文件内容已更新，但浏览器可能用了缓存的 index.html）')
    elif not j.get('partsLen'):
        print('  ⇒ parts 为空 ⇒ 该热区没有可用的驱动件（映射问题）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
