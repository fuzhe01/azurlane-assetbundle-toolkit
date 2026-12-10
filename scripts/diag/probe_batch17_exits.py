"""验证 12 项的出口候选是否真实存在（真页面 typeof）。

## 为什么必须这一步
```
上一轮 D35 的教训：出口名是猜的（at.enable / KEY2ROWS_CACHE）
⇒ 必须先 typeof 确认，再写判据
```

## 判据
```
每个候选出口在真页面里 typeof 一次：
  'function'  ⇒ 可调用
  'object'    ⇒ 可读
  'undefined' ⇒ 不存在（候选名错误，需重新找）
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

CANDIDATES = [
    '__l2T3Hold', '__l2Type3', '__l2DownTouch', '__l2Active',
    '__l2ConstFit', '__l2Type13', '__l2Type14',
    '__l2XiaqiBoard', '__l2Xiaqi',
    '__l2ListenerDbg', '__l2StateSets',
    '__l2MoveCheckStep', '__l2ActionIdx', '__l2ActionListIndex',
    '__l2StopDrag', '__l2DragState',
    # 已知存在的（作对照，证明扫描方法有效）
    '__l2RowsOf', '__l2GetGate', '__l2GateDbg', '__l2play',
    'L2DGameConst', '__l2HudCollect',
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
    cur = c.ev('location.href')
    if 'gallery_v2' not in str(cur):
        print('导航...')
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

    print('=== 出口存在性扫描 ===')
    found, missing = [], []
    for name in CANDIDATES:
        ty = c.ev('typeof window.%s' % name)
        if ty in (None, 'undefined'):
            missing.append((name, ty))
            print('  MISS  %-22s %r' % (name, ty))
        else:
            found.append((name, ty))
            print('  OK    %-22s %r' % (name, ty))

    print()
    print('=== 汇总 ===')
    print('  存在 %d / 不存在 %d' % (len(found), len(missing)))
    print('  不存在清单: %s' % ', '.join(x[0] for x in missing))
    print()
    print('  ⇒ 不存在的候选必须重新找真名，不能凭想')
finally:
    c.close()