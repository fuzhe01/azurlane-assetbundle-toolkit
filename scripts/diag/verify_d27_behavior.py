"""D27 行为验证：按真实 ctx 签名调用 __l2ListenerApply。

## 为什么之前只能做数据侧
```
我原以为 ctx 是 {draw_able_name, action}，
实际实现（index.html:5504-5510）是按**通道**取不同字段：
  ch===1 → ctx.actionName
  ch===2 → ctx.draw
  ch===3 → ctx.idle
  ch===4..7 → 直接 return false（真源 getChangeCheckName 恒 nil）
⇒ 我之前传 {draw_able_name, action} ⇒ matchName 恒 null ⇒ 恒 return false
  ⇒ 所以「合法通道也返回 false」是我传错了参数，不是实现坏了
```

## 真源（live2ddrag.lua:215-233 getChangeCheckName）
```lua
if ch == ON_ACTION_PLAY(1)        then return ev.action          -- 动作名
elseif ch == ON_ACTION_DRAG_CLICK(2)  then return ev.draw_able_name  -- 区名
elseif ch == ON_ACTION_CHANGE_IDLE(3) then return ev.idle        -- idle 号
end
return nil                                                        -- 4/5/6/7 恒 nil
```

## 判据（成对，有区分力）
```
① 通道 4/5/6/7 → 必须 return false（真源恒 nil）
② 通道 1 + 空 ctx → false
③ 通道 2 + 真实 draw（该模型 listener_data 里有）→ 走通到候选匹配阶段
④ 通道 3 + 真实 idle 号 → 走通
⑤ 阴性：通道 2 + 不存在的 draw → false（无候选匹配）
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'aersasi_3'   # 有 2 条 listener_data
PAGE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL

pass_ = 0
fail = 0


def chk(n, cond, ev=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-50s %s' % (n, ev))
    else:
        fail += 1
        print('  FAIL %-50s %s' % (n, ev))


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
    print('=== D27 行为验证（真源 live2ddrag.lua:215-233 getChangeCheckName）===')
    print('  ctx 真实签名: ch=1→actionName / ch=2→draw / ch=3→idle / 4-7→恒 false')
    chk('D27a __l2ListenerApply 是函数',
        c.ev('typeof window.__l2ListenerApply') == 'function')

    # ① 通道 4-7 必须恒 false
    r1 = c.ev('(function(){try{'
              'var out={};'
              'for(var ch=4;ch<=7;ch++){'
              '  out[ch]=window.__l2ListenerApply(ch,'
              '    {actionName:"x",draw:"y",idle:"3"});'
              '}'
              'return JSON.stringify(out);'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  通道 4-7:', r1)
    r1j = {}
    try:
        r1j = json.loads(r1 or '{}')
    except Exception:
        pass
    chk('D27b 通道 4-7 恒 false（真源 return nil）',
        all(r1j.get(str(k)) is False for k in (4, 5, 6, 7)),
        str({k: r1j.get(str(k)) for k in (4, 5, 6, 7)}))

    # ② 缺 ctx 必须 false
    r2 = c.ev('(function(){try{'
              'return JSON.stringify({'
              'a:window.__l2ListenerApply(1,null),'
              'b:window.__l2ListenerApply(2,undefined),'
              'c:window.__l2ListenerApply(3,{})});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  缺 ctx:', r2)
    r2j = {}
    try:
        r2j = json.loads(r2 or '{}')
    except Exception:
        pass
    chk('D27c 缺 ctx / 空 ctx 均 false',
        r2j.get('a') is False and r2j.get('b') is False and r2j.get('c') is False,
        str(r2j))

    # ③ 通道 1/2/3 传对应字段
    # 🔴 2026-12-10 修正：
    #   **通道号来自 listener_data.type**，不是 change[0][0]（那是 mode）
    #   实测 aersasi_3:
    #     TouchDrag18: listener_data.type=1, change=[[2,["touch_idle30"],0],...]
    #     TouchDrag1 : listener_data.type=1, change=[[1,["touch_drag1"],1]]
    #   => type 才是通道，change[0][0] 是 mode
    r3 = c.ev('(function(){try{'
              'var rs=window.__l2RowsOf(%s)||[];'
              'var row=null, ld=null;'
              'for(var i=0;i<rs.length;i++){'
              '  var L=rs[i].listener_data||(rs[i].at&&rs[i].at.listener_data);'
              '  if(L&&L.change&&L.change.length){row=rs[i];ld=L;break;}'
              '}'
              'if(!row) return JSON.stringify({err:"no-ld"});'
              'var ch=Number(ld.type);'
              'var out={draw:String(row.draw||""),action:String(row.action||""),'
              '         param:String(row.param||""),listenerType:ch,'
              '         change0:ld.change[0]};'
              '/* 按 listenerType 选字段 */'
              'if(ch===1){ out.call=window.__l2ListenerApply(1,'
              '  {actionName:String(row.action||row.param||"")}); }'
              'else if(ch===2){ out.call=window.__l2ListenerApply(2,'
              '  {draw:String(row.draw||"")}); }'
              'else if(ch===3){ out.call=window.__l2ListenerApply(3,'
              '  {idle:"idle1"}); }'
              '/* 同时按 change 里的名字试（change[0][1] 是被写的目标名）*/'
              'var nm0=(ld.change[0][1]||[])[0]||"";'
              'out.byChangeName=window.__l2ListenerApply(ch,{actionName:nm0,draw:nm0,idle:nm0});'
              'return JSON.stringify(out);'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
              % json.dumps(MODEL))
    print('  通道 1/2/3 用正确字段名:', r3)
    r3j = {}
    try:
        r3j = json.loads(r3 or '{}')
    except Exception:
        pass
    chk('D27d 读到 listener_data.type（通道）', r3j.get('listenerType') is not None,
        'type=%r change0=%r' % (r3j.get('listenerType'), r3j.get('change0')))
    if 'err' not in r3j:
        # 至少要有一次非 false，否则说明"恒 false"（无区分力）
        vals = [r3j.get('call'), r3j.get('byChangeName')]
        chk('D27e 至少一条路径返回非 false（有区分力）',
            any(v not in (False, None) for v in vals),
            'call=%r byChangeName=%r' % (r3j.get('call'), r3j.get('byChangeName')))

    # ④ 阴性：不存在的名字 → false
    r4 = c.ev('(function(){try{'
              'return JSON.stringify({'
              'a:window.__l2ListenerApply(2,{draw:"NoSuchDrawXYZ"}),'
              'b:window.__l2ListenerApply(1,{actionName:"no_such_action_xyz"}),'
              'c:window.__l2ListenerApply(3,{idle:"idle999"})});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  阴性（不存在的名字）:', r4)
    r4j = {}
    try:
        r4j = json.loads(r4 or '{}')
    except Exception:
        pass
    chk('D27f 阴性：不存在的名字返回 false',
        r4j.get('a') is False and r4j.get('b') is False and r4j.get('c') is False,
        str(r4j))
finally:
    c.close()

print()
print('=' * 64)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 64)
sys.exit(0 if fail == 0 else 1)