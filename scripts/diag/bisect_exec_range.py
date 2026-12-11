"""二分定位：执行流在 L5043 之后、L12287 之前哪一行中断。

## 方法
```
在区间内均匀取若干行下断点，看哪些命中。
命中的最大行号 = 执行流到达的最远处。
```

## 注意
```
必须每命中一次立刻 resume，否则页面卡死。
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'aerbien_3'
PAGE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL

# 二分探测点（全部在 renderLive2D 体内，且都是可执行语句行）
PROBES = [
    (5043, '已知命中（对照）'),
    (5400, ''),
    (5800, ''),
    (6200, ''),
    (6400, '（renderLive2D 的 try 结束在 6397，这里是之后）'),
    (7000, ''),
    (8000, ''),
    (9000, ''),
    (10000, ''),
    (11000, ''),
    (12000, ''),
    (12287, '已知未命中（对照）'),
]


def find_page():
    for p in [9785, 9222, 9333]:
        try:
            with urllib.request.urlopen(
                    'http://127.0.0.1:%d/json/list' % p, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            for t in lst:
                if t.get('type') == 'page' and not str(t.get('url', '')).startswith('edge://'):
                    return p, t
        except Exception:
            continue
    return None, None


class Conn:
    def __init__(self, u):
        self.ws = websocket.create_connection(u, timeout=40)
        self._id = 0

    def cmd(self, m, p=None):
        self._id += 1
        mid = self._id
        self.ws.send(json.dumps({'id': mid, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == mid:
                return r

    def ev(self, e):
        r = self.cmd('Runtime.evaluate', {'expression': e, 'returnByValue': True,
                                          'awaitPromise': True})
        res = r.get('result', {})
        if 'exceptionDetails' in res:
            return '__EXC__'
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


port, t = find_page()
if not t:
    print('无 CDP')
    sys.exit(2)
c = Conn(t['webSocketDebuggerUrl'])
hits = {}
try:
    c.cmd('Debugger.enable')
    c.cmd('Page.enable')

    print('=== 下 %d 个断点 ===' % len(PROBES))
    for line, note in PROBES:
        r = c.cmd('Debugger.setBreakpointByUrl', {
            'lineNumber': line - 1,
            'urlRegex': r'gallery_v2/index\.html.*'})
        locs = (r.get('result') or {}).get('locations') or []
        print('  L%-6d locs=%d %s' % (line, len(locs), note[:30]))

    print()
    print('=== reload + 切 tab ===')
    c.cmd('Page.navigate', {'url': PAGE + '&t=' + str(int(time.time()))})
    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NF";})()')

    deadline = time.time() + 70
    clicked = False
    ready_at = None
    while time.time() < deadline:
        try:
            c.ws.settimeout(0.4)
            r = json.loads(c.ws.recv())
        except Exception:
            r = None
        finally:
            try:
                c.ws.settimeout(40)
            except Exception:
                pass

        if r and r.get('method') == 'Debugger.paused':
            fr = (r.get('params') or {}).get('callFrames') or []
            if fr:
                ln = (fr[0].get('location') or {}).get('lineNumber', -1) + 1
                fn = fr[0].get('functionName') or '(anon)'
                hits[ln] = hits.get(ln, 0) + 1
                print('  ⏸ L%d in %s' % (ln, fn))
            c.cmd('Debugger.resume')
            continue

        if not clicked:
            st = None
            try:
                st = c.ev('typeof window.__l2play')
            except Exception:
                st = None
            if st == 'function':
                print('  切 tab')
                try:
                    print('   cut:', c.ev(CUT))
                except Exception:
                    pass
                clicked = True
                ready_at = time.time()
            elif time.time() > deadline - 45:
                try:
                    c.ev(CUT)
                except Exception:
                    pass
                clicked = True
                ready_at = time.time()
        else:
            if ready_at and time.time() - ready_at > 8:
                break

    print()
    print('=== 命中汇总（按行号排序）===')
    for line, note in PROBES:
        n = hits.get(line, 0)
        print('  L%-6d %s  %s' % (line, '✅ ×%d' % n if n else '—', note[:26]))
    mx = max(hits.keys()) if hits else None
    print()
    if mx:
        print('⇒ 执行到的最远断点：L%d' % mx)
        below = [l for l, _ in PROBES if l > mx]
        if below:
            print('⇒ 下一段区间：L%d 之后、L%d 之前' % (mx, min(below)))
finally:
    try:
        c.cmd('Debugger.disable')
    except Exception:
        pass
    c.close()