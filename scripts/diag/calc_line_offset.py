"""算 CDP 脚本行号 vs 磁盘 index.html 行号的偏移。

## 为什么错位
```
CDP 的 scriptId=1261 是**内联 <script> 块**，不是整个 index.html。
⇒ 它的第 N 行 ≠ index.html 的第 N 行
⇒ 必须算出块起始行号，做偏移换算
```

## 方法
```
用唯一文本锚点：在磁盘找出 CDP 某行内容的唯一出处，
两者行号差 = 偏移。
```
"""
import io
import json
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402

PAGE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3'
DISK = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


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

    # 拿 scriptId=1261 的源码（若变了就重新取）
    r = c.cmd('Debugger.setBreakpointByUrl', {
        'lineNumber': 12421, 'urlRegex': r'gallery_v2/index\.html.*'})
    locs = (r.get('result') or {}).get('locations') or []
    sid = locs[0]['scriptId'] if locs else None
    print('scriptId:', sid)

    r = c.cmd('Debugger.getScriptSource', {'scriptId': sid})
    src = (r.get('result') or {}).get('scriptSource') or ''
    lines = src.split('\n')
    print('CDP 脚本行数:', len(lines))

    disk = io.open(DISK, encoding='utf-8', errors='replace').read().split('\n')
    print('磁盘 index.html 行数:', len(disk))

    # 用唯一锚点算偏移：取 CDP 若干非空、足够独特的行，去磁盘找
    print()
    print('=== 算偏移（用多个锚点交叉验证）===')
    offsets = []
    for cdpline in [100, 500, 1000, 5000, 12000, 20000]:
        if cdpline >= len(lines):
            continue
        txt = lines[cdpline].strip()
        if len(txt) < 20:
            continue
        # 在磁盘里找
        found = [i for i, l in enumerate(disk) if l.strip() == txt]
        if len(found) == 1:
            off = found[0] - cdpline
            offsets.append(off)
            print('  CDP L%-6d → 磁盘 L%-6d  offset=%+d' % (cdpline + 1, found[0] + 1, off))
        else:
            print('  CDP L%-6d 锚点不唯一（%d 处），跳过' % (cdpline + 1, len(found)))

    print()
    if offsets:
        from collections import Counter
        cnt = Counter(offsets)
        common, n = cnt.most_common(1)[0]
        print('⇒ 最常见 offset = %+d（%d/%d 一致）' % (common, n, len(offsets)))
        print()
        print('=== 换算关键行 ===')
        for cdpline, why in [(12422, 'CDP: const _rowUsable 断点'), (12424, ''),
                             (12437, ''), (12532, '')]:
            print('  CDP L%-6d → 磁盘 L%-6d  %s' % (cdpline, cdpline + common, why))
    else:
        print('无法算偏移')
finally:
    try:
        c.cmd('Debugger.disable')
    except Exception:
        pass
    c.close()