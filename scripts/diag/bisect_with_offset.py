"""用正确的行号换算（磁盘 - 719）重新下断点，定位 __l2Type3HoldTest。

## 前情
```
CDP 的 scriptId 是**内联 <script> 块**，其第 N 行 ≠ index.html 第 N 行
实测 offset = +719（CDP 行 + 719 = 磁盘行），5/5 锚点一致
⇒ 我此前用磁盘行号 12532 下断点，实际断在磁盘 L13251（无关代码）
⇒ 整晚的"未命中"全部是行号错位造成的假信号
```

## 本轮
```
磁盘行 → CDP 行：cdp = disk - 719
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

# 磁盘行号（我在磁盘文件里看到的真实行）
DISK_PROBES = [
    (12287, '__l2ClickCdState 赋值'),
    (12362, '__l2ApplyDownTarget 赋值'),
    (12422, 'const _rowUsable'),
    (12424, 'const _type3RowsOf'),
    (12437, '}catch(e){}  ← 该 try 收尾'),
    (12440, 'type=3 注释开始'),
    (12523, 'ticker.add(_type3HoldTick)'),
    (12532, 'window.__l2Type3HoldTest='),
    (12538, 'HoldTest 内部 return'),
    (5043, '__l2ChainModel 赋值（对照）'),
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

    print('=== ① 用换算后的 CDP 行号下断点 ===')
    bp_map = {}
    for disk, note in DISK_PROBES:
        cdp_line = disk - OFFSET          # 0-based = disk-1-OFFSET+... 见下
        # CDP lineNumber 是 0-based；磁盘行是 1-based
        # disk 1-based → 0-based disk = disk-1
        # cdp 0-based = (disk-1) - OFFSET
        cdp0 = (disk - 1) - OFFSET
        r = c.cmd('Debugger.setBreakpointByUrl', {
            'lineNumber': cdp0,
            'urlRegex': r'gallery_v2/index\.html.*'})
        res = r.get('result') or {}
        locs = res.get('locations') or []
        actual = (locs[0].get('lineNumber', -1) + 1) if locs else None
        bp_map[disk] = actual
        print('  disk L%-6d → cdp0=%-6d  actual=%s  %s'
              % (disk, cdp0, actual, note[:26]))

    print()
    print('=== ② reload + 切 tab ===')
    c.cmd('Page.navigate', {'url': PAGE + '&t=' + str(int(time.time()))})
    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NF";})()')

    want = set(bp_map.values()) - {None}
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
            if ready_at and time.time() - ready_at > 10:
                break

    print()
    print('=== ③ 命中汇总（换算回磁盘行）===')
    for disk, note in DISK_PROBES:
        act = bp_map.get(disk)
        n = hits.get(act, 0) if act else 0
        print('  disk L%-6d %-28s %s' % (disk, note[:26], '✅ ×%d' % n if n else '—'))

    print()
    print('=== ④ 出口实际状态 ===')
    for name in ['__l2ChainModel', '__l2ClickCdState', '__l2ApplyDownTarget',
                 '__l2Type3HoldTest', '__l2T3Dbg']:
        print('  %-24s %s' % (name, c.ev('typeof window.%s' % name)))
finally:
    try:
        c.cmd('Debugger.disable')
    except Exception:
        pass
    c.close()