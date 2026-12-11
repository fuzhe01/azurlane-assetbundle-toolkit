"""二分 L12287 → L12532：执行流是否到达 __l2Type3HoldTest 的赋值行。

## 前一步的结论
```
L12287 __l2ClickCdState  ✅ 命中
L12532 __l2Type3HoldTest — 未命中
⇒ 区间 L12287..L12532 之间某处中断
```

## 本轮探测点
```
L12362 __l2ApplyDownTarget   （已知之前测是 undefined）
L12422 const _rowUsable      （我上次改动的位置）
L12443 }catch(e){}           （那个 try 的收尾）
L12500 附近
L12523 ticker.add
L12532 __l2Type3HoldTest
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

PROBES = [
    (12287, '对照：已知命中'),
    (12362, '__l2ApplyDownTarget'),
    (12390, ''),
    (12422, 'const _rowUsable'),
    (12440, ''),
    (12460, ''),
    (12490, ''),
    (12510, ''),
    (12523, 'ticker.add'),
    (12532, '__l2Type3HoldTest'),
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
    for line, note in PROBES:
        r = c.cmd('Debugger.setBreakpointByUrl', {
            'lineNumber': line - 1,
            'urlRegex': r'gallery_v2/index\.html.*'})
        locs = (r.get('result') or {}).get('locations') or []
        if not locs:
            print('  ⚠️ L%d 无位置（可能不在脚本内）%s' % (line, note))

    print('=== reload + 切 tab ===')
    c.cmd('Page.navigate', {'url': PAGE + '&t=' + str(int(time.time()))})
    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NF";})()')

    deadline = time.time() + 70
    clicked = False
    ready_at = None
    interesting = set(l for l, _ in PROBES)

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
                if ln in interesting:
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
                    c.ev(CUT)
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
    print('=== 命中汇总 ===')
    for line, note in PROBES:
        n = hits.get(line, 0)
        print('  L%-6d %-24s %s' % (line, note[:22], '✅ ×%d' % n if n else '—'))

    mx = max(hits.keys()) if hits else None
    if mx:
        print()
        print('⇒ 最远到达 L%d' % mx)
        rest = [l for l, _ in PROBES if l > mx]
        if rest:
            print('⇒ 下一段: L%d .. L%d' % (mx, min(rest)))
finally:
    try:
        c.cmd('Debugger.disable')
    except Exception:
        pass
    c.close()