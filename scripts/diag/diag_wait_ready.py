"""诊断：为什么 wait_ready 拿不到任何状态。

## 现象
```
last=(None, None, None)   ← 150s 内一次都没读到
但独立诊断脚本连续 5 次都成功读到 location.href
⇒ 差别在 wait_ready 内部或 ev 实现
```

## 本脚本
复刻 wait_ready 的调用序列，逐步打印，定位差异。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

ROOT = r'D:\azurlane-assetbundle-toolkit'
CHROME = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
port = 9823
prof = os.path.join(ROOT, '.diag', 'edge_diag%d' % port)
os.makedirs(prof, exist_ok=True)
url = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3'

print('启动...')
chrome_tree.launch([CHROME, '--headless=new', '--remote-debugging-port=%d' % port,
                    '--remote-allow-origins=*', '--user-data-dir=' + prof,
                    '--no-first-run', '--no-default-browser-check',
                    '--disable-background-timer-throttling',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--window-size=1600,1000', url],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for i in range(60):
    try:
        tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port, timeout=3))
        tt = [x for x in tabs if 'gallery_v2' in x.get('url', '')
              and x.get('webSocketDebuggerUrl')]
        if tt:
            ws = websocket.create_connection(tt[0]['webSocketDebuggerUrl'],
                                             timeout=15, max_size=None)
            break
    except Exception:
        pass
    time.sleep(1)

if ws is None:
    print('无 target')
    sys.exit(1)

mid = [0]


def ev(expr):
    """完全照抄 verify_hud_group3 的实现。"""
    mid[0] += 1
    try:
        ws.settimeout(20)
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        m = json.loads(ws.recv())
        if m.get('id') != mid[0]:
            return '__ID_MISMATCH__'
        r = m.get('result', {})
        if r.get('exceptionDetails'):
            return 'EVALERR ' + str(r['exceptionDetails'])[:100]
        return r.get('result', {}).get('value')
    except Exception as e:
        nm = type(e).__name__
        if nm in ('WebSocketTimeoutException', 'ConnectionResetError',
                  'WebSocketConnectionClosedException', 'ConnectionAbortedError',
                  'OSError'):
            raise RuntimeError('cdp-disconnected: %s' % nm)
        raise


print('=== 照抄 wait_ready 的调用序列 ===')
t0 = time.time()
for rnd in range(15):
    try:
        href = ev('location.href')
        rs = ev('document.readyState')
        flag = ev('String(!!(window.__l2HudCollect&&window.__l2ModelRef&&window.__l2ModelRef()))==="true"')
        print('  第%2d轮 t=%4.1fs  href=%s  rs=%s  flag=%r'
              % (rnd + 1, time.time() - t0, str(href)[-26:], rs, flag))
        if isinstance(href, str) and 'aerbien_3' in href and rs == 'complete' and flag == 'true':
            print('  ✅ 就绪')
            break
    except RuntimeError as e:
        print('  第%2d轮 t=%4.1fs  RuntimeError: %s' % (rnd + 1, time.time() - t0, str(e)[:60]))
    except Exception as e:
        print('  第%2d轮 t=%4.1fs  %s: %s' % (rnd + 1, time.time() - t0, type(e).__name__, str(e)[:60]))
    time.sleep(2)

try:
    ws.close()
except Exception:
    pass