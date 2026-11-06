#!/usr/bin/env python3
"""诊断 __l2ModeToBlend 为什么是 undefined。"""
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
PREF = os.path.join(ROOT, '.diag', 'mbdbg')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aersasi_2')
    ap.add_argument('--port', type=int, default=9872)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={a.port}',
                        '--remote-allow-origins=*', f'--user-data-dir={PREF}',
                        '--no-first-run', '--no-default-browser-check',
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
                    return {'__exc': str(r['exceptionDetails'])[:300]}
                return r.get('result', {}).get('value')
        return None

    for _ in range(50):
        time.sleep(0.8)
        if ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
              "const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])"
              "?L.app.stage.children[0].internalModel:null;"
              "return !!(im&&im.coreModel);})()", 20) is True:
            break

    print('=' * 88)
    print('__l2ModeToBlend 诊断')
    print('=' * 88)

    v = ev("""(()=>{
      const o = {
        hasMode2Blend: typeof window.__l2ModeToBlend,
        hasExecDump: typeof window.__l2ExecDump,
        hasWriteDefaults: typeof window.__l2writeDefaults,
        hasCurveSetOf: typeof window.__l2CurveSetOf,
        hasHitUse: typeof window.__l2_HITUSE,
        hasHITGEOM: typeof window.__l2_HITGEOM,
        l2State: typeof window.l2State,
        META: typeof window.__L2D_META,
        CURVES: typeof window.__MOTION_CURVES,
        l2dMap: typeof window.__SHIP_L2D_MAP,
      };
      return JSON.stringify(o);
    })()""", 30)
    print(f'\n所有探针出口:\n  {v}')

    # 直接看 renderLive2D 是否抛错
    v2 = ev("""(()=>{
      // 检查 paramExec 是否存在（它是闭包内的，需通过 __l2ExecDump 间接判断）
      const d = window.__l2ExecDump ? window.__l2ExecDump() : null;
      return JSON.stringify({execDumpWorked: !!d, keys: d?Object.keys(d).length:-1});
    })()""", 20)
    print(f'\n__l2ExecDump: {v2}')

    # 抓 console 错误
    v3 = ev("""(()=>{
      return JSON.stringify({
        errs: (window.__l2errors||[]).slice(0,5),
        hasErrCollector: !!window.__l2errors
      });
    })()""", 20)
    print(f'\n错误收集: {v3}')

    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
