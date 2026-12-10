"""修 zones/carried/rings 的数据源（用正确字段）。

## 上一轮的错误
```
我用的数据源：__actionStatePinsByModel[skinKey]  →  空对象
实际数据在：Output/gallery_v2/l2d_behavior/<model>.json 的 stateParams
  adaerbote_3: stateParams = {All_Angle: {...}, ParamMouthBDisplay: {...}, ...}  len=3
  124/131 文件有 stateParams

⇒ 我查错了字段名（查 gated_params / clip_state_carry，实际是 stateParams）
```

## 正确映射
```
zones   ← l2d_behavior.stateParams 的键 + core 实时值  → [[pid, value]]
          （SIREN 的 state = statePids.map(pid => [pid, value]))
carried ← 同上，过滤 |value| > 0.05
rings   ← __l2ActionListTrace（已确认定义于 L3175/3215/12872，需查形态）
```

## 页面里 how to get behavior
```
__l2Behavior / __l2BehaviorStats / __l2BehaviorZone
```


## ⚠️ 本脚本是**清单工具，不是验证**
```
不做断言、不断言真伪、退出码恒 0（除非环境不可用）。
它的输出需要人读，不能当"通过"的凭据。
若要看真正的验证，请跑 verify_*.py。
```
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ═══ ① 先确认真页面能拿到 behavior 的 stateParams ═══
import urllib.request
import websocket
import time

MODEL = 'adaerbote_3'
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
    if MODEL not in str(c.ev('location.href')):
        c.cmd('Page.navigate', {'url': PAGE + '&v=' + str(int(time.time()))})
        for _ in range(55):
            time.sleep(1)
            try:
                if MODEL in str(c.ev('location.href')):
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
            if c.ev('typeof window.__l2HudCollect') == 'function' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                ready = True
                break
        except Exception:
            pass
        if i == 10 and not ready:
            c.ev(CUT)
    print('就绪:', ready, ' 模型:', MODEL)

    print()
    print('=== ① 页面里 behavior 的出口 ===')
    for n in ['__l2Behavior', '__l2BehaviorStats', '__l2BehaviorZone', '__l2BehaviorLoadErr']:
        print('  %-24s %s' % (n, c.ev('typeof window.%s' % n)))

    print()
    print('=== ② __l2Behavior 的 stateParams ===')
    r = c.ev('(function(){try{'
             # 🔴 2026-12-10 审核修（P1-5）：__l2Behavior 必须传模型名
             #   index.html:3384 = BEHAVIOR_CACHE[String(m||'')] ⇒ 不传恒 null
             'var s=window.__l2HudCollect?window.__l2HudCollect():null;'
             'var sk=s?s.skinKey:"";'
             'var f=window.__l2Behavior;'
             'var b=(typeof f==="function"&&sk)?f(sk):(f||null);'
             'if(!b) return JSON.stringify({err:"null"});'
             'var sp=b.stateParams||null;'
             'return JSON.stringify({'
             'keys:Object.keys(b).slice(0,10),'
             'stateParamsType:sp?Object.prototype.toString.call(sp):"null",'
             'stateParamsN:sp?(Array.isArray(sp)?sp.length:Object.keys(sp).length):0,'
             'spSample:sp?JSON.stringify(sp).slice(0,120):""'
             '});}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print(' ', r)

    print()
    print('=== ③ __l2ActionListTrace 的形态（rings 数据源）===')
    r2 = c.ev('(function(){try{'
              'var v=window.__l2ActionListTrace;'
              'if(v===undefined) return JSON.stringify({err:"undef"});'
              'var val=(typeof v==="function")?v():v;'
              'return JSON.stringify({ty:Object.prototype.toString.call(val),'
              'sample:JSON.stringify(val).slice(0,160)});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print(' ', r2)
finally:
    c.close()