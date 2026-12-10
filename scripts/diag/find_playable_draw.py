"""找能真正播成功（产生 advance）的 draw，供 rings 验证用。

## 现状
```
xiafei_4 的 TouchIdle5/10/15 都是 type=3（DRAG_CLICK_RANGE）
__l2FireTrigger 返回 ok:false，因为 type=3 需要时间门槛
⇒ advance 0 条 ⇒ 新判据正确 FAIL
```

## 要找
```
① action_list.length > 1（多动作，才会写 trace）
② type 不是 3（避免时间门槛）
③ 或者直接遍历所有 draw 试触发，找 returns ok:true 的
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'xiafei_4'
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
    for i in range(45):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2HudCollect') == 'function' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                break
        except Exception:
            pass
        if i == 10:
            c.ev(CUT)

    print('=== 遍历所有多动作 draw，找能播成功的 ===')
    r = c.ev('(function(){try{'
             'var rs=window.__l2RowsOf(%s)||[];'
             'var out=[];'
             'for(var i=0;i<rs.length;i++){'
             '  var al=rs[i].action_list;'
             '  if(!Array.isArray(al)||al.length<2) continue;'
             '  var d=String(rs[i].draw||"");'
             '  var at=rs[i].at||{};'
             '  var ret=null;'
             '  try{ ret=window.__l2FireTrigger(d,0); }catch(e){ ret="EXC"; }'
             '  var ok=false;'
             '  try{ ok=(JSON.parse(ret).ok===true); }catch(e2){}'
             '  out.push({draw:d,type:Number(at.type),n:al.length,ok:ok,'
             '            ret:String(ret).slice(0,80)});'
             '  if(ok) break;'
             '}'
             'return JSON.stringify(out);'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
             % json.dumps(MODEL))
    print(r[:1200])
finally:
    c.close()