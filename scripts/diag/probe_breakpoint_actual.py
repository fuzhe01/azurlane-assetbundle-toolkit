"""查断点 L12422/L12424 的实际解析位置 + 该行的真实源码。

## 为什么要查
```
CDP 的 setBreakpointByUrl 返回的 location 可能与请求行不同
（断点会吸附到最近的"可断点"位置）
⇒ 必须看 actualLocation.scriptId + lineNumber + 该行源码
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

PAGE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3'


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
try:
    c.cmd('Debugger.enable')
    c.cmd('Page.enable')
    c.cmd('Page.navigate', {'url': PAGE + '&t=' + str(int(time.time()))})
    time.sleep(8)

    print('=== ① 找 index.html 对应的 scriptId ===')
    r = c.cmd('Debugger.getScriptSource', {'scriptId': '1'})
    # 先列出所有脚本
    # 用 Debugger.scriptParsed 事件需要监听；改用 evaluate 拿不了
    # 换个办法：直接下断点看返回的 scriptId
    targets = [
        (12422, 'const _rowUsable'),
        (12424, 'const _type3RowsOf'),
        (12437, '}catch(e){}'),
    ]
    script_ids = {}
    for line, note in targets:
        r = c.cmd('Debugger.setBreakpointByUrl', {
            'lineNumber': line - 1,
            'urlRegex': r'gallery_v2/index\.html.*'})
        res = r.get('result') or {}
        locs = res.get('locations') or []
        print('  L%-6d %-20s locations=%d' % (line, note, len(locs)))
        for L in locs:
            sid = L.get('scriptId')
            ln = L.get('lineNumber')
            col = L.get('columnNumber')
            script_ids[sid] = True
            print('        → scriptId=%s 实际行=%s 列=%s' % (sid, ln + 1, col))

    print()
    print('=== ② 取该脚本源码，打印目标行附近 ===')
    for sid in script_ids:
        r = c.cmd('Debugger.getScriptSource', {'scriptId': sid})
        src = (r.get('result') or {}).get('scriptSource') or ''
        lines = src.split('\n')
        print('  scriptId=%s  总行数=%d' % (sid, len(lines)))
        for probe in (12422, 12424, 12437, 12532):
            idx = probe - 1
            if 0 <= idx < len(lines):
                print('    L%-6d %r' % (probe, lines[idx][:90]))
        break
finally:
    try:
        c.cmd('Debugger.disable')
    except Exception:
        pass
    c.close()