"""批17 剩余 7 项：出口清单 + 二层验证（typeof + 读载荷）。

## 不再猜名字
```
先 grep window\\.__l2\\w*\\s*= 拿到全部 501 个真名，
再按关键词分组挑候选。
```

## 本轮候选（来自上一步的索引）
```
D20  __l2ApplyDownTarget / __l2DownTargetDbg
D21  __l2FitByContent / __l2PinsConstWins / __l2SirenFit / __l2RefitNow
D24  __l2Type13Pass / __l2Type13Reach
D25  （无）
D30  __l2ListenerApplied / __l2ListenerApply
D31  __l2PartStep / __l2PartStepRows / __l2StepReact
D32  __l2ActionListIdx / __l2ActionListState / __l2ActionListTrace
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

CAND = [
    ('D20', '__l2ApplyDownTarget'),
    ('D20', '__l2DownTargetDbg'),
    ('D21', '__l2FitByContent'),
    ('D21', '__l2FitPad'),
    ('D21', '__l2FitLegacy'),
    ('D21', '__l2SirenFit'),
    ('D21', '__l2PinsConstWins'),
    ('D21', '__l2RefitNow'),
    ('D24', '__l2Type13Pass'),
    ('D24', '__l2Type13Reach'),
    ('D30', '__l2ListenerApply'),
    ('D30', '__l2ListenerApplied'),
    ('D31', '__l2PartStep'),
    ('D31', '__l2PartStepRows'),
    ('D31', '__l2StepReact'),
    ('D32', '__l2ActionListIdx'),
    ('D32', '__l2ActionListState'),
    ('D32', '__l2ActionListTrace'),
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
try:
    c.cmd('Network.enable')
    c.cmd('Network.setCacheDisabled', {'cacheDisabled': True})
    c.cmd('Page.navigate', {'url': PAGE + '&v=' + str(int(time.time()))})
    for _ in range(55):
        time.sleep(1)
        try:
            if c.ev('document.readyState') == 'complete':
                break
        except Exception:
            pass
    CUT = ('(function(){var t=document.getElementById("mTabs");'
           'for(var i=0;i<t.children.length;i++){var c=t.children[i];'
           'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "ok"}}return "nf"})()')
    c.ev(CUT)
    ready = False
    for i in range(45):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2TJBridge') == 'object':
                ready = True
                break
        except Exception:
            pass
        if i == 10 and not ready:
            c.ev(CUT)
    print('就绪:', ready)
    print()
    print('=== 出口二层验证 ===')
    usable = {}
    for code, n in CAND:
        ty = c.ev('typeof window.%s' % n)
        if ty in (None, 'undefined'):
            print('  %-4s %-24s MISS' % (code, n))
            continue
        # 尝试读值（对象直接读，函数尝试调用）
        if ty == 'object':
            v = c.ev('(function(){try{return JSON.stringify(window.%s).slice(0,60)}'
                     'catch(e){return "__EXC__"}})()' % n)
        elif ty == 'function':
            v = c.ev('(function(){try{var r=window.%s();'
                     'return (r===undefined)?"__undef__":JSON.stringify(r).slice(0,60)}'
                     'catch(e){return "__EXC__"+String(e).slice(0,30)}})()' % n)
        else:
            v = c.ev('String(window.%s).slice(0,60)' % n)
        ok = v is not None and not str(v).startswith('__EXC__')
        print('  %-4s %-24s %-10s %s' % (code, n, ty, str(v)[:56]))
        if ok:
            usable.setdefault(code, []).append(n)

    print()
    print('=== 各项可用出口 ===')
    for code in ['D20', 'D21', 'D24', 'D25', 'D30', 'D31', 'D32']:
        u = usable.get(code)
        print('  %-4s %s' % (code, ', '.join(u) if u else '🔴 无可用出口'))
finally:
    c.close()