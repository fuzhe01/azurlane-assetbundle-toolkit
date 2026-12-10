"""用正确偏移重新二分：找执行流在 renderLive2D 里到底停在哪。

## 前情
```
L12422 const _rowUsable   ← 磁盘行
我在此插入桥接（L12456-12459）
但 __l2TJBridge 仍是 undefined
⇒ 执行流没到 L12456

必须用**正确偏移**重新二分：
  CDP lineNumber(0-based) = (disk_line - 1) - 719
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
OFFSET = 719

DISK_PROBES = [
    (5043, '__l2ChainModel（已知命中的对照）'),
    (12362, '__l2ApplyDownTarget'),
    (12422, 'const _rowUsable'),
    (12458, '桥接赋值（本轮插入）'),
    (12467, '}catch(e){} try 收尾'),
    (12470, 'type=3 注释'),
    (12532, 'window.__l2Type3HoldTest='),
    (12600, ''),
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
        self.ws = websocket.create_connection(u, timeout=45)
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
    c.cmd('Network.enable')
    c.cmd('Network.setCacheDisabled', {'cacheDisabled': True})

    print('=== 下断点（disk → cdp0 = disk-1-719）===')
    bp = {}
    for disk, note in DISK_PROBES:
        cdp0 = (disk - 1) - OFFSET
        r = c.cmd('Debugger.setBreakpointByUrl', {
            'lineNumber': cdp0, 'urlRegex': r'gallery_v2/index\.html.*'})
        locs = (r.get('result') or {}).get('locations') or []
        actual = (locs[0].get('lineNumber') + 1) if locs else None
        bp[disk] = actual
        print('  disk L%-6d cdp0=%-6d actual=%-6s %s' % (disk, cdp0, actual, note[:24]))

    print()
    print('=== reload + 切 tab ===')
    c.cmd('Page.navigate', {'url': PAGE + '&fresh=' + str(int(time.time()))})
    CUT = ('(function(){var t=document.getElementById("mTabs");'
           'for(var i=0;i<t.children.length;i++){var c=t.children[i];'
           'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "ok"}}return "nf"})()')

    want = set(bp.values()) - {None}
    deadline = time.time() + 75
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
                c.ws.settimeout(45)
            except Exception:
                pass

        if r and r.get('method') == 'Debugger.paused':
            fr = (r.get('params') or {}).get('callFrames') or []
            if fr:
                ln = (fr[0].get('location') or {}).get('lineNumber', -1) + 1
                fn = fr[0].get('functionName') or '(anon)'
                if ln in want:
                    hits[ln] = hits.get(ln, 0) + 1
                    print('  ⏸ cdp L%d (= disk L%d) in %s'
                          % (ln, ln + OFFSET, fn))
            c.cmd('Debugger.resume')
            continue

        if not clicked:
            st = None
            try:
                st = c.ev('typeof window.__l2play')
            except Exception:
                st = None
            if st == 'function' or time.time() > deadline - 50:
                try:
                    c.ev(CUT)
                except Exception:
                    pass
                clicked = True
                ready_at = time.time()
        else:
            if ready_at and time.time() - ready_at > 12:
                break

    print()
    print('=== 命中汇总 ===')
    for disk, note in DISK_PROBES:
        act = bp.get(disk)
        n = hits.get(act, 0) if act else 0
        print('  disk L%-6d %-30s %s' % (disk, note[:28], '✅ ×%d' % n if n else '—'))

    print()
    print('=== 出口状态 ===')
    for n in ['__l2TJBridge', '__l2Type3HoldTest', '__l2ClickCdState',
              '__l2ApplyDownTarget', '__l2ChainModel']:
        print('  %-24s %s' % (n, c.ev('typeof window.%s' % n)))
finally:
    try:
        c.cmd('Debugger.disable')
    except Exception:
        pass
    c.close()