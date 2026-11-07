#!/usr/bin/env python3
"""§350c 诊断：`lafeiii_3` 的 `_truthStateFor` 为什么返回空（pin 表建不起来）。"""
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
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_truth_state_lafeiii'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'tsdbg_{int(time.time())}')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10740', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        url + '?ship=lafeiii_3'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10740/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=150):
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

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    print(f'[ready] {ok} {secs}s')
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('\n=== ① KEY2ROWS_CACHE 是否有 lafeiii_3 ===')
    print(' ', ev("""(()=>{try{
      const c=window.__l2Rows? window.__l2Rows() : null;
      const rows=Array.isArray(c)?c:null;
      return JSON.stringify({ok:!!rows, n:rows?rows.length:0,
                             withStateSets:rows?rows.filter(r=>r&&r.state_sets).length:0,
                             sample:rows?rows.filter(r=>r&&r.state_sets).slice(0,3):null});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n=== ② 播 touch_drag3 后再看 pin 表与本行 state_sets ===')
    ev("(()=>{try{window.__l2play('touch_drag3');}catch(e){}return 1;})()", 25)
    time.sleep(2.5)
    print(' ', ev("""(()=>{try{
      const as=(window.__actionStatePinsByModel||{})['lafeiii_3']||{};
      return JSON.stringify({asGroups:Object.keys(as).length, as:as});
    }catch(e){return 'ERR';}})()""", 30))

    print('\n=== ③ 页面对 touch_drag3 的 state_sets 行（从 rows 里找）===')
    print(' ', ev("""(()=>{try{
      const rows=window.__l2Rows?window.__l2Rows():null;
      if(!Array.isArray(rows)) return 'no-rows';
      const hit=rows.filter(r=>r&&r.state_sets&&(r.state_sets['touch_drag3']!==undefined||r.action==='touch_drag3'));
      return JSON.stringify({n:hit.length, sample:hit.slice(0,2)});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())