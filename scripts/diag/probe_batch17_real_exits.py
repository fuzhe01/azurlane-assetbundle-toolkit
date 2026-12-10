"""验证批17 的真实出口能否用于判据（逐个 typeof + 尝试读值）。

## 前一步的教训
```
我猜的 15 个出口名全部不存在（typeof undefined）
真实出口是另一套命名（见下方 REAL）
⇒ 本脚本对**真实名**做第二层验证：
   不只 typeof，还要能**读出有意义的载荷**
```

## 判据
```
每个出口：
  typeof       必须是 function/object
  可调用返回值  不能是 undefined / null（除非该出口本就是开关）
  ⇒ 只有"能读出载荷"的出口才算可用于判据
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

# (项, 出口名, 调用表达式)
REAL = [
    ('D19', '__l2T3Dbg', 'window.__l2T3Dbg()'),
    ('D19', '__l2Type3HoldTest', 'window.__l2Type3HoldTest()'),
    ('D20', '__l2DownTargetDbg', 'window.__l2DownTargetDbg()'),
    ('D20', '__l2ApplyDownTarget', 'typeof window.__l2ApplyDownTarget'),
    ('D24', '__l2Type13Pass', 'window.__l2Type13Pass()'),
    ('D24', '__l2Type13Reach', 'window.__l2Type13Reach()'),
    ('D26', '__l2XiaqiMoves', 'window.__l2XiaqiMoves'),
    ('D26', '__l2XiaqiResult', 'window.__l2XiaqiResult'),
    ('D26', '__l2XiaqiLimit', 'window.__l2XiaqiLimit'),
    ('D27', '__l2ListenerApply', 'typeof window.__l2ListenerApply'),
    ('D27', '__l2ChangeIn', 'window.__l2ChangeIn()'),
    ('D27', '__l2ListenerApplied', 'window.__l2ListenerApplied'),
    ('D32', '__l2ActionListIdx', 'window.__l2ActionListIdx()'),
    ('D32', '__l2ActionListTrace', 'window.__l2ActionListTrace()'),
    ('D33', '__l2ApplyStopDrag', 'window.__l2ApplyStopDrag()'),
    ('D33', '__l2StopDragApplied', 'window.__l2StopDragApplied()'),
    ('D33', '__l2DragState', 'window.__l2DragState()'),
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
        self.ws = websocket.create_connection(u, timeout=30)
        self._id = 0

    def cmd(self, m, p=None):
        self._id += 1
        self.ws.send(json.dumps({'id': self._id, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self._id:
                return r

    def ev(self, e):
        r = self.cmd('Runtime.evaluate', {'expression': e, 'returnByValue': True,
                                          'awaitPromise': True})
        res = r.get('result', {})
        if 'exceptionDetails' in res:
            return '__EXC__ ' + str(res['exceptionDetails'].get('text'))[:50]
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
try:
    if 'gallery_v2' not in str(c.ev('location.href')):
        c.cmd('Page.navigate', {'url': PAGE})
        for _ in range(40):
            time.sleep(1)
            try:
                if 'gallery_v2' in str(c.ev('location.href')):
                    break
            except Exception:
                pass
    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NF";})()')
    c.ev(CUT)
    for i in range(30):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2play') == 'function':
                break
        except Exception:
            pass
        if i == 7:
            c.ev(CUT)

    print('=== 真实出口二层验证（typeof + 读载荷）===')
    usable = []
    for code, name, expr in REAL:
        ty = c.ev('typeof window.%s' % name)
        if ty in (None, 'undefined'):
            print('  %-4s %-24s MISS' % (code, name))
            continue
        val = c.ev('(function(){try{var v=%s;'
                   'if(v===undefined) return "__undef__";'
                   'if(v===null) return "__null__";'
                   'if(typeof v==="object") return JSON.stringify(v).slice(0,80);'
                   'return String(v).slice(0,80)}catch(e){'
                   'return "__EXC__"+String(e).slice(0,40)}})()' % expr)
        ok = val not in ('__undef__', '__EXC__') and val is not None
        print('  %-4s %-24s %-10s %s'
              % (code, name, ty, ('✓ ' + str(val)[:55]) if ok else '✗ ' + str(val)[:40]))
        if ok:
            usable.append((code, name, expr, val))

    print()
    print('=== 汇总 ===')
    by_code = {}
    for code, name, expr, val in usable:
        by_code.setdefault(code, []).append(name)
    for code in ['D19', 'D20', 'D24', 'D26', 'D27', 'D32', 'D33']:
        if code in by_code:
            print('  %-4s 可用: %s' % (code, ', '.join(by_code[code])))
        else:
            print('  %-4s 🔴 无可用出口' % code)
    for code in ['D21', 'D25', 'D30', 'D31']:
        print('  %-4s 🔴 代码里无出口（需新增或改用数据侧判据）' % code)
finally:
    c.close()