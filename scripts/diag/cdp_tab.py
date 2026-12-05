"""探针共用：CDP 页面 + rAF 保活（照 §158 续五/续六 的实证方案）。

## 为什么必须有
`--headless=new` 的页面会被判成后台文档 ⇒ `document.visibilityState` 变 hidden
⇒ 浏览器停掉 requestAnimationFrame ⇒ `PIXI.Ticker.shared.count` 不再增长。
实测（同一台机、同一页面）：
```
不加任何保活                              → rAF 推进 7 帧（≈1 fps），ticker 长期 Δ0
只加 --disable-renderer-backgrounding     → 0 帧（无效）
Page.setWebLifecycleState('active')       → 仍 ≈1 fps（无效）
Emulation.setFocusEmulationEnabled(true)  → 393 帧 ≈ 49 fps，visibility 恒 visible
```
⚠️ 但**只做一次不够**：加载约 20 秒后渲染器仍会失去「前台窗口」身份，
出帧源降到精确 1 Hz（gapMax 193ms → 1033ms），而 `visibilityState` / `hasFocus`
**两个属性都看不出问题**。实测调一次 `Page.bringToFront` 能让 1.5 fps 立刻回到 60.0。
⇒ 所以必须 **每 8 秒重发一次**。
"""
import json
import os
import random
import subprocess
import sys
import threading
import time
import urllib.request

_THIS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_THIS))
for p in (os.path.join(_ROOT, 'scripts', 'diag'), os.path.join(_ROOT, 'scripts')):
    if p not in sys.path:
        sys.path.insert(0, p)

import paths as P
import chrome_tree
import websocket

KEEPALIVE_PERIOD = 8.0


class Tab:
    """CDP 页面 + 周期保活。"""

    def __init__(self, url, win=(1400, 1000), gpu=True, keepalive=True):
        port = random.randint(9510, 9899)
        prof = os.path.join(P.ROOT, '.diag', 'chrome_kp_%d' % port)
        self.profile = prof
        flags = [P.CHROME, '--headless=new',
                 '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                 '--user-data-dir=%s' % prof, '--no-first-run',
                 '--no-default-browser-check',
                 '--disable-background-timer-throttling',
                 '--disable-backgrounding-occluded-windows',
                 '--disable-renderer-backgrounding',
                 '--window-size=%d,%d' % win, url]
        if not gpu:
            flags = [f for f in flags if '--headless' not in f or True]
            flags += ['--enable-unsafe-swiftshader', '--use-angle=swiftshader']
        self.proc = chrome_tree.launch(flags, profile=prof,
                                       stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL)
        wsu = None
        for _ in range(120):
            try:
                t = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port))
                pg = [x for x in t if x.get('type') == 'page' and x.get('webSocketDebuggerUrl')]
                if pg:
                    wsu = pg[0]['webSocketDebuggerUrl']
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not wsu:
            raise RuntimeError('no CDP page tab')
        self.ws = websocket.create_connection(wsu, timeout=180, max_size=None)
        self._id = 0
        self._lock = threading.Lock()
        self.cmd('Page.enable')
        self.cmd('Runtime.enable')
        self._alive = keepalive
        self._kp_stop = False
        if keepalive:
            self._poke()
            self._kp = threading.Thread(target=self._kp_loop, daemon=True)
            self._kp.start()

    def _poke(self):
        try:
            self.cmd('Emulation.setFocusEmulationEnabled', {'enabled': True})
        except Exception:
            pass
        try:
            self.cmd('Page.bringToFront')
        except Exception:
            pass

    def _kp_loop(self):
        while not self._kp_stop:
            time.sleep(KEEPALIVE_PERIOD)
            if self._kp_stop:
                break
            self._poke()

    def cmd(self, m, p=None):
        with self._lock:
            self._id += 1
            mid = self._id
            self.ws.send(json.dumps({'id': mid, 'method': m, 'params': p or {}}))
            while True:
                msg = json.loads(self.ws.recv())
                if msg.get('id') == mid:
                    if 'error' in msg:
                        raise RuntimeError(msg['error'])
                    return msg.get('result')

    def ev(self, expr, timeout=30):
        r = self.cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                          'awaitPromise': True, 'timeout': timeout * 1000})
        if r.get('exceptionDetails'):
            return None
        return (r.get('result') or {}).get('value')

    def close(self):
        self._kp_stop = True
        try:
            self.ws.close()
        except Exception:
            pass
        try:
            chrome_tree.kill_tree(getattr(self.proc, 'pid', None),
                                  profile=getattr(self, 'profile', None))
        except Exception:
            pass
