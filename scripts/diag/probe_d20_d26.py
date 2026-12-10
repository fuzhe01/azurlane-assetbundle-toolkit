"""D20/D26 出口实测（用正确方法：先切 tab 等就绪，再查）。

## 上一轮的教训
```
之前报 __l2ApplyDownTarget / __l2XiaqiMoves 都是 undefined
但那是**页面未就绪时**查的
D19 的经验：必须等 renderLive2D 跑完（__l2TJBridge 出现）
⇒ 本轮统一用「等 renderLive2D 建立桥接」作为就绪判据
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
    for _ in range(50):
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

    print('=== 等 renderLive2D 就绪（以 __l2TJBridge 为判据）===')
    ready = False
    for i in range(40):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2TJBridge') == 'object' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                ready = True
                print('  就绪 t+%ds' % (i + 1))
                break
        except Exception:
            pass
        if i == 10 and not ready:
            c.ev(CUT)

    if not ready:
        print('  ⚠️ 未就绪，出口状态可能不准')

    print()
    print('=== 出口实测（就绪后）===')
    NAMES = [
        ('D19', '__l2TJBridge'),
        ('D19', '__l2Type3HoldTest'),
        ('D20', '__l2ApplyDownTarget'),
        ('D20', '__l2DownTargetDbg'),
        ('D26', '__l2XiaqiMoves'),
        ('D26', '__l2XiaqiResult'),
        ('D26', '__l2XiaqiLimit'),
        ('D26', '__l2XiaqiAI'),
        ('对照', '__l2ChainModel'),
        ('对照', '__l2ClickCdState'),
    ]
    for code, n in NAMES:
        ty = c.ev('typeof window.%s' % n)
        # 若是 function，尝试调用
        val = ''
        if ty == 'function':
            try:
                v = c.ev('(function(){try{var r=window.%s();'
                         'return (r===undefined)?"__undef__":'
                         'JSON.stringify(r).slice(0,50)}catch(e){'
                         'return "__EXC__"+String(e).slice(0,40)}})()' % n)
                val = str(v)[:50]
            except Exception:
                pass
        print('  %-4s %-24s %-10s %s' % (code, n, ty, val))
finally:
    c.close()