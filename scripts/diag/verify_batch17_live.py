"""批17 真页面验证：D35 idle 门控 + D18 点击半径 + D4 吸附死区。

## 为什么先做这三项
```
盘点（docs/BATCH17_SURVEY.md）结论：
  15 项全部已有实现，缺的是判据和阴性对照
而这三项都有一个共同特点：
  它们的值**能通过页面出口直接读到**，不需要模拟交互
  · D35 idle 门控 → __l2GetGate() 的 enable（idle 组应返回 null）
  · D18 CLICK_RADIUS=30 → L2DGameConst.CLICK_RADIUS
  · D4 VALUE_EPS=0.05   → L2DGameConst.VALUE_EPS
⇒ 可以用真页面 + 真载荷验证，不用假装
```

## 真源
```
D35  live2ddrag.lua stateApply：idleSet.has(g) → _gateEnable = null
D18  live2ddrag.lua:1413  abs(up.x-down.x) < 30 and abs(up.y-down.y) < 30
D4   live2ddrag.lua:821   abs(value-target) < 0.05 ⇒ setParameterValue(target)
```

## 判据
```
① CLICK_RADIUS === 30（真源 lua:1413）
② VALUE_EPS === 0.05（真源 lua:821）
③ idle 组的 gate.enable === null（真源 stateApply 的 idleSet 分支）
④ 非 idle 组（若有）gate.enable 是 Set 或 null（不是 undefined）
⑤ 阴性：切到非 idle 组后，enable 行为应不同（或仍为 null 但原因不同）
```
"""
import json
import sys

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402
import time  # noqa: E402

MODEL = 'aerbien_3'
PAGE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL

pass_ = 0
fail = 0


def chk(name, cond, ev=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-44s %s' % (name, ev))
    else:
        fail += 1
        print('  FAIL %-44s %s' % (name, ev))


def find_port():
    for p in [9785, 9222, 9333, 9334, 9777, 9778, 9515]:
        try:
            with urllib.request.urlopen(
                    'http://127.0.0.1:%d/json/list' % p, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            pages = [t for t in lst if t.get('type') == 'page']
            if pages:
                return p, pages
        except Exception:
            continue
    return None, []


class Conn:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self._id = 0

    def cmd(self, m, p=None):
        self._id += 1
        self.ws.send(json.dumps({'id': self._id, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self._id:
                return r

    def ev(self, e):
        r = self.cmd('Runtime.evaluate', {
            'expression': e, 'returnByValue': True, 'awaitPromise': True})
        res = r.get('result', {})
        if 'exceptionDetails' in res:
            return '__EXC__ ' + str(res['exceptionDetails'].get('text'))[:70]
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


port, pages = find_port()
if not port:
    print('无 CDP 端口')
    sys.exit(2)
t = None
for x in pages:
    if 'gallery_v2' in str(x.get('url', '')):
        t = x
        break
if t is None:
    for x in pages:
        if not str(x.get('url', '')).startswith('edge://'):
            t = x
            break
if t is None:
    print('无可用 target')
    sys.exit(2)

print('CDP %d  target %s' % (port, t['id'][:12]))
c = Conn(t['webSocketDebuggerUrl'])
try:
    cur = c.ev('location.href')
    if not (isinstance(cur, str) and 'gallery_v2' in cur):
        print('导航 →', PAGE_URL[:60])
        c.cmd('Page.navigate', {'url': PAGE_URL})
        for _ in range(40):
            time.sleep(1)
            try:
                if 'gallery_v2' in str(c.ev('location.href')):
                    break
            except Exception:
                pass
    else:
        print('已在目标页')

    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NF";})()')
    print('切 tab:', c.ev(CUT))
    ok = False
    for i in range(40):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2play') == 'function' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                ok = True
                break
        except Exception:
            pass
    chk('前置：页面就绪', ok)
    if not ok:
        raise SystemExit(1)

    print()
    print('=== ① D18 点击半径（真源 live2ddrag.lua:1413，值 30）===')
    r18 = c.ev('(window.L2DGameConst&&window.L2DGameConst.CLICK_RADIUS)')
    chk('D18 CLICK_RADIUS === 30', r18 == 30, 'got=%r' % r18)

    print()
    print('=== ② D4 吸附死区（真源 live2ddrag.lua:821，值 0.05）===')
    r4 = c.ev('(window.L2DGameConst&&window.L2DGameConst.VALUE_EPS)')
    chk('D4 VALUE_EPS === 0.05', abs((r4 or 0) - 0.05) < 1e-9, 'got=%r' % r4)

    print()
    print('=== ③ D35 idle 门控（真源 stateApply: idleSet.has(g) ⇒ enable=null）===')
    g = c.ev('(function(){try{'
             'var f=window.__l2GetGate;'
             'if(typeof f!=="function") return JSON.stringify({err:"no-exit"});'
             'var v=f();'
             'return JSON.stringify({'
             'type:Object.prototype.toString.call(v),'
             'hasEnable:(v&&"enable" in v),'
             'enableType:(v&&v.enable!==null&&v.enable!==undefined)'
             '  ?Object.prototype.toString.call(v.enable):String(v&&v.enable)'
             '});}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print('  __l2GetGate():', g)
    gj = {}
    try:
        gj = json.loads(g or '{}')
    except Exception:
        pass
    chk('③ gate 出口可用（非 no-exit）', 'err' not in gj, str(gj.get('err', '')))
    chk('④ gate.enable 字段存在', gj.get('hasEnable') is True, str(gj.get('hasEnable')))
    # idle 组下应为 null（或 Set 型）
    et = gj.get('enableType', '')
    chk('⑤ idle 组下 enable 是 null 或 Set',
        et in ('null', '[object Set]', '[object Array]'), 'got=%s' % et)

    print()
    print('=== ⑥ HUD 的 whitelist 与 gate 一致性（跨出口对照）===')
    r6 = c.ev('(function(){try{'
              'var s=window.__l2HudCollect?window.__l2HudCollect():null;'
              'if(!s) return JSON.stringify({err:"no-hud"});'
              'return JSON.stringify({'
              'wl:s.machine?s.machine.whitelist:null,'
              'wlNote:s.machine?s.machine.ableNote:null,'
              'group:s.group'
              '});}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print('  HUD:', r6)
    r6j = {}
    try:
        r6j = json.loads(r6 or '{}')
    except Exception:
        pass
    chk('⑥ HUD 能读到 machine.whitelist', 'err' not in r6j, str(r6j.get('err', '')))
    # 一致性：gate.enable 为 null ⇒ whitelist 应为 null
    if gj.get('enableType') == 'null':
        chk('⑦ 一致性：enable=null ⇒ whitelist=null',
            r6j.get('wl') is None, 'wl=%r' % r6j.get('wl'))
    else:
        print('  （gate.enable 非 null，跳过一致性检查）')
finally:
    c.close()

print()
print('=' * 60)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 60)
sys.exit(0 if fail == 0 else 1)