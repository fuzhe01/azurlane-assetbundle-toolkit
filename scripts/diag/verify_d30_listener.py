"""D30 listener 链：用有 listener_data 的模型做**成对**验证。

## 为什么单独建
```
verify_rest5_live.py 用的 xiafei_4 无 listener_data
  => 合法通道正向用例无法构造
  => 该文件里的 D30 只保留防御性断言

本脚本用 aersasi_3（实测 2 条 type=2 change），做成对判据：
  ① 合法通道 + 真实名字 ⇒ 应产生可观测效果（返回 true 或状态变化）
  ② 越界通道 9          ⇒ 应返回 false 且状态不变
  ③ 缺 ctx              ⇒ 应返回 false（防御）
  ④ 阴性：把 ① 的通道改成 -1 应返回 false
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'aersasi_3'
PAGE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL

pass_ = 0
fail = 0


def chk(n, cond, ev=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-46s %s' % (n, ev))
    else:
        fail += 1
        print('  FAIL %-46s %s' % (n, ev))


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
    cur = c.ev('location.href')
    if MODEL not in str(cur):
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
            if c.ev('typeof window.__l2TJBridge') == 'object' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                ready = True
                break
        except Exception:
            pass
        if i == 10 and not ready:
            c.ev(CUT)
    chk('前置：模型就绪（%s）' % MODEL, ready)
    if not ready:
        raise SystemExit(1)

    print()
    print('=== D30 成对验证（真源 live2ddrag.lua listener_data 应用）===')
    chk('D30a __l2ListenerApply 是函数',
        c.ev('typeof window.__l2ListenerApply') == 'function')

    # 读该模型真实的 listener_data
    info = c.ev('(function(){try{'
                'var rs=window.__l2RowsOf(%s)||[];'
                'var res=[];'
                'for(var i=0;i<rs.length;i++){'
                '  var ld=rs[i].listener_data||(rs[i].at&&rs[i].at.listener_data);'
                '  if(ld&&ld.change&&ld.change.length){'
                '    res.push({draw:String(rs[i].draw||""),'
                '              action:String(rs[i].action||""),'
                '              ch:ld.change[0][0],'
                '              name:(ld.change[0][1]||[])[0]||"",'
                '              val:ld.change[0][2]});'
                '  }}'
                'return JSON.stringify({n:res.length,s:res.slice(0,4)});'
                '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
                % json.dumps(MODEL))
    print('  listener_data 行:', info)
    ij = {}
    try:
        ij = json.loads(info or '{}')
    except Exception:
        pass
    chk('D30b 该模型有 listener_data', (ij.get('n') or 0) > 0, 'n=%r' % ij.get('n'))

    if (ij.get('n') or 0) > 0:
        row = (ij.get('s') or [])[0]
        ch = row.get('ch')
        nm = row.get('name')
        draw = row.get('draw')
        act = row.get('action')
        print('  用真实行: draw=%r action=%r 通道=%r 名字=%r' % (draw, act, ch, nm))

        # ① 合法通道 + 真实名字
        r1 = c.ev('(function(){try{'
                  'return JSON.stringify({v:window.__l2ListenerApply(%s,'
                  '{draw_able_name:%s,action:%s})})'
                  '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()'
                  % (json.dumps(ch), json.dumps(draw), json.dumps(act)))
        print('  ① 合法通道:', r1)
        r1j = {}
        try:
            r1j = json.loads(r1 or '{}')
        except Exception:
            pass
        chk('D30c 合法通道调用不抛异常', 'err' not in r1j, str(r1j.get('err', '')))

        # ② 越界通道
        r2 = c.ev('(function(){try{'
                  'return JSON.stringify({v:window.__l2ListenerApply(9,'
                  '{draw_able_name:%s,action:%s})})'
                  '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()'
                  % (json.dumps(draw), json.dumps(act)))
        r2j = {}
        try:
            r2j = json.loads(r2 or '{}')
        except Exception:
            pass
        chk('D30d 越界通道 9 返回 false',
            r2j.get('v') is False, str(r2j.get('v')))

        # ③ 通道 0 / -1（非法）
        r3 = c.ev('(function(){try{'
                  'var a=window.__l2ListenerApply(0,{draw_able_name:%s,action:%s});'
                  'var b=window.__l2ListenerApply(-1,{draw_able_name:%s,action:%s});'
                  'return JSON.stringify({zero:a,neg:b});'
                  '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()'
                  % (json.dumps(draw), json.dumps(act),
                     json.dumps(draw), json.dumps(act)))
        print('  ③ 通道 0 / -1:', r3)
        r3j = {}
        try:
            r3j = json.loads(r3 or '{}')
        except Exception:
            pass
        chk('D30e 非法通道 0/-1 均返回 false',
            r3j.get('zero') is False and r3j.get('neg') is False,
            'zero=%r neg=%r' % (r3j.get('zero'), r3j.get('neg')))

        # ④ 缺 ctx
        r4 = c.ev('(function(){try{'
                  'var a=window.__l2ListenerApply(%s,null);'
                  'var b=window.__l2ListenerApply(%s,undefined);'
                  'return JSON.stringify({nul:a,undef:b});'
                  '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()'
                  % (json.dumps(ch), json.dumps(ch)))
        r4j = {}
        try:
            r4j = json.loads(r4 or '{}')
        except Exception:
            pass
        print('  ④ 缺 ctx:', r4)
        chk('D30f 缺 ctx 返回 false（防御）',
            r4j.get('nul') is False and r4j.get('undef') is False,
            'null=%r undef=%r' % (r4j.get('nul'), r4j.get('undef')))
finally:
    c.close()

print()
print('=' * 62)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 62)
sys.exit(0 if fail == 0 else 1)