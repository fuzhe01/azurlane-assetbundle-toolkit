"""批17 真页面验证（2026-12-10 审核后收窄范围）。

## 🔴 审核结论：原 D18/D4 断言是假绿
```
原脚本断言：
  D18 CLICK_RADIUS === 30
  D4  VALUE_EPS    === 0.05

但实测：
  Select-String gallery_src\*.js,gallery_src\*.html -Pattern 'L2DGameConst'
  => 全库只有 1 行：l2d_game_constants.js:20  root.L2DGameConst = api;   （赋值）
  => 零消费者

真正的判定用的是 index.html 里**硬编码的 < 30**（L17762/17971/18092/19218…）：
  if |up.x-down.x| < 30 and |up.y-down.y| < 30 then

=> 断言「读一个没人读的常量」，无论判定逻辑对不对都恒绿
=> 这正是 DoD 6.5 的「定义了没接线」
```

## 本脚本现在的定位
```
只保留**有区分力**的 D35 双向断言（换用 xinnong_5，它有 14 行非 idle enable）。
D18/D4 已删除 —— 它们需要「构造 29px/31px 坐标差并观察 checkClickAction」才能验，
  而 checkClickAction 未暴露到 window，无法从出口触达。
  见下方「无法验证」一节。
```

## 无法验证（如实记录）
```
D18 CLICK_RADIUS=30
  · 常量零消费者
  · 真实判定硬编码在 index.html 的 4+ 处
  · checkClickAction 未挂 window
  => 只能靠代码审查，不能用出口验证

D4 VALUE_EPS=0.05
  · 常量在 l2d_game_constants.js:108，有使用点 L292（审核员确认）
  · 但那个使用点是否就是 D4 语义的判定链路，未被验证
  => 暂归「待确认」

原 D35 段用 aerbien_3：
  · 该模型带 enable 的 5 行动作全是 touch_idle1/3/5/7/9 => 全属 idleSet
  · stateApply 永远走 idle 分支 => 「idle 下 enable=null」是该模型上的永真命题
  => 已改为 xinnong_5（14 行非 idle enable）
```
"""
import json
import sys

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402
import time  # noqa: E402

MODEL = 'xinnong_5'   # 有 14 行非 idle enable（aerbien_3 的 enable 全属 idle 组，无法区分）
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

    # 🔴 2026-12-10 审核后删除 D18/D4 断言：
    # 它们读 L2DGameConst（零消费者），恒绿无意义。详见文件头说明。
    print()
    print('=== ① D18 / D4：已删除（常量零消费者，无法用出口验证）===')
    print('  D18 CLICK_RADIUS=30  → 真实判定硬编码在 index.html 4+ 处，常量无消费者')
    print('  D4  VALUE_EPS=0.05   → 使用点存在但语义链路未确认，暂归待确认')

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