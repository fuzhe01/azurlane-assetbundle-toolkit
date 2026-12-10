"""双时点 + 多次统计：确认出口存在性（audit-exit-map 指定的有区分力判据）。

## 审核的决定性结论
同一 map_exits_boundary.py，审核实测 6/8 出口存在，与我之前"全 undefined"冲突
⇒ 是时序抖动，不是产品缺陷
⇒ 判据：双时点（READY / __l2play 后）+ 多次统计

## 本脚本（只读）
对 8 个关键出口，在三个时点各读 N 次：
  T0: GALLERY 就绪（页面 READY）
  T1: 反复切 tab 直到 __l2play===function
  T2: T1 后再等 3 秒
统计每个出口在每个时点的存在次数（N=5），看是否稳定
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket
import chrome_tree

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'
port = 24100
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_2pt_%d' % port)
os.makedirs(prof, exist_ok=True)
url = '%s?ship=aerbien_3&_t=%d' % (BASE, int(time.time()))

KEYS = ['__l2Rows', '__l2DragState', '__l2StopDragApplied',
        '__l2ClickCdState', '__l2TJBridge', '__l2Type3HoldTest',
        '__l2ActionListState', '__l2XiaqiMoves']

proc = chrome_tree.launch(
    [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
     '--remote-allow-origins=*', '--user-data-dir=' + prof,
     '--no-first-run', '--no-default-browser-check',
     '--noerrdialogs', '--do-not-de-elevate',
     '--disable-background-timer-throttling',
     '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
     '--window-size=1600,1000', url],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

try:
    for _ in range(40):
        time.sleep(1)
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            if [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]:
                break
        except Exception:
            pass
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
        lst = json.loads(r.read().decode('utf-8'))
    gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
          and x.get('webSocketDebuggerUrl')]
    ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'], timeout=25, max_size=None)
    mid = [10]

    def ev(expr):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return 'EXC'
                return r.get('result', {}).get('value')

    def sample():
        parts = ["'%s':typeof window.%s" % (k, k) for k in KEYS]
        raw = ev('(function(){return JSON.stringify({%s})})()' % ','.join(parts))
        try:
            return json.loads(raw)
        except Exception:
            return {}

    N = 5

    def measure(label):
        rows = [sample() for _ in range(N)]
        print('  %s（%d 次）:' % (label, N))
        for k in KEYS:
            vals = [r.get(k, '?') for r in rows]
            n_def = sum(1 for v in vals if v != 'undefined')
            print('    %-24s %d/%d 存在   %s' % (k, n_def, N, vals))
        return rows

    try:
        # T0: GALLERY 就绪
        for _ in range(60):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)
        print('=== T0: GALLERY 就绪 ===')
        t0 = measure('T0')

        # T1: 切 tab 直到 __l2play
        CUT = ("(function(){var t=document.getElementById('mTabs');"
               "if(!t)return 0;for(var i=0;i<t.children.length;i++)"
               "{var c=t.children[i];if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")
        clicks = 0
        for _ in range(60):
            if ev('typeof window.__l2play') == 'function':
                break
            ev(CUT)
            clicks += 1
            time.sleep(2)
        print()
        print('=== T1: 切 tab %d 次 + __l2play=function ===' % clicks)
        t1 = measure('T1')

        # T2: 再等 3 秒
        time.sleep(3)
        print()
        print('=== T2: T1 后再等 3 秒 ===')
        t2 = measure('T2')

        print()
        print('=== 判读 ===')
        for k in KEYS:
            n0 = sum(1 for r in t0 if r.get(k) != 'undefined')
            n1 = sum(1 for r in t1 if r.get(k) != 'undefined')
            n2 = sum(1 for r in t2 if r.get(k) != 'undefined')
            print('  %-24s T0=%d T1=%d T2=%d' % (k, n0, n1, n2))
    finally:
        try:
            ws.close()
        except Exception:
            pass
finally:
    try:
        subprocess.run(['cmd', '/c', 'taskkill', '/F', '/T', '/PID', str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except Exception:
        pass
    try:
        if proc.poll() is None:
            proc.kill()
    except Exception:
        pass
    try:
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
              "Where-Object { $_.CommandLine -like '*%s*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
              % prof.replace('\\', '\\\\'))
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
    except Exception:
        pass
    shutil.rmtree(prof, ignore_errors=True)