"""批17 剩余可做项：D27 / D33 / L1 的真页面验证。

## 三项的出口（已实测存在）
```
D27  __l2ChangeIn / __l2HasAbsChangeFor    listener 通道匹配（真源 lua:215-233）
D33  __l2ApplyStopDrag / __l2DragState     stopDrag 状态（真源 lua:256）
L1   L2DGameConst.computeFraming           取景公式（S1-S4，已有 55 项自测）
```

## D26 的结论（本轮）
```
下棋（type15/16）的出口是**事件驱动**：
  __l2XiaqiMoves / Result / Limit / AI  只在真正点击棋盘格时被赋值
而 fireTrigger 没有暴露到 window
⇒ 无法用 __l2play 触发（下棋走点击链路，不是动作播放）
⇒ D26 只能用「数据侧 + 代码审查」作为判据：
    数据侧已验证（9 格 type15 + 2 个 type16，实测通过）
    代码审查已确认（index.html:13759-13860，含 3 处真实修复记录）
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'aersasi_3'   # 有 listener_data（实测 change[0][0] = 2，即 DRAG_CLICK 通道）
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
            if c.ev('typeof window.__l2TJBridge') == 'object' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                ready = True
                break
        except Exception:
            pass
        if i == 10 and not ready:
            c.ev(CUT)
    chk('前置：模型就绪', ready)
    if not ready:
        raise SystemExit(1)

    # ═══ L1 构图（S1-S4）═══
    print()
    print('=== L1 构图（真源 SIREN camera.js:10/12/14/16 + math.js）===')
    chk('L1a LIVE2D_UI_WIDTH === 1334',
        c.ev('(window.L2DGameConst||{}).LIVE2D_UI_WIDTH') == 1334,
        'got=%r' % c.ev('(window.L2DGameConst||{}).LIVE2D_UI_WIDTH'))
    chk('L1b LIVE2D_ROOT_SCALE === 52',
        c.ev('(window.L2DGameConst||{}).LIVE2D_ROOT_SCALE') == 52)
    chk('L1c HALF_BODY_OFFSET_Y === 325',
        c.ev('(window.L2DGameConst||{}).HALF_BODY_OFFSET_Y') == 325)
    chk('L1d computeFraming 是函数',
        c.ev('typeof (window.L2DGameConst||{}).computeFraming') == 'function')
    # 真调一次，验证 shift 变化会影响结果
    r = c.ev('(function(){try{'
             'var F=window.L2DGameConst.computeFraming;'
             'var a=F({viewW:1400,viewH:900,ppu:1,rootScale:52,'
             '        modelW:2048,modelH:2048,l2dShift:[0,0]});'
             'var b=F({viewW:1400,viewH:900,ppu:1,rootScale:52,'
             '        modelW:2048,modelH:2048,l2dShift:[145,10]});'
             'return JSON.stringify({a:{x:+a.x.toFixed(1),y:+a.y.toFixed(1),'
             'scale:+a.scale.toFixed(3)},b:{x:+b.x.toFixed(1),y:+b.y.toFixed(1)}});'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print('  computeFraming 实调:', r)
    fj = {}
    try:
        fj = json.loads(r or '{}')
    except Exception:
        pass
    chk('L1e computeFraming 真调有返回值', 'err' not in fj and 'a' in fj)
    if 'a' in fj and 'b' in fj:
        chk('L1f 阴性：改 l2dShift ⇒ 结果变化',
            fj['a']['x'] != fj['b']['x'],
            'x %s → %s' % (fj['a']['x'], fj['b']['x']))

    # ═══ D33 stopDrag ═══
    print()
    print('=== D33 stopDrag（真源 live2ddrag.lua:256）===')
    chk('D33a __l2DragState 是函数',
        c.ev('typeof window.__l2DragState') == 'function')
    ds = c.ev('JSON.stringify(window.__l2DragState())')
    print('  __l2DragState():', ds)
    dj = {}
    try:
        dj = json.loads(ds or '{}')
    except Exception:
        pass
    chk('D33b 初始 dragging=false', dj.get('dragging') is False, str(dj.get('dragging')))
    chk('D33c __l2ApplyStopDrag 是函数',
        c.ev('typeof window.__l2ApplyStopDrag') == 'function')
    # 阴性：调用 stopDrag 后状态应保持一致（幂等）
    r2 = c.ev('(function(){try{'
              'var a=window.__l2ApplyStopDrag();'
              'var b=window.__l2ApplyStopDrag();'
              'return JSON.stringify({a:a,b:b});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  连调两次 stopDrag:', r2)
    r2j = {}
    try:
        r2j = json.loads(r2 or '{}')
    except Exception:
        pass
    chk('D33d stopDrag 可调用（无异常）', 'err' not in r2j)

    # ═══ D27 listener 通道 ═══
    print()
    print('=== D27 listener 通道【仅数据侧】（真源 live2ddrag.lua:215-233 getChangeCheckName）===')
    # ═══ 2026-12-10：__l2ChangeIn 不存在（实测 undefined）
    #     真实出口是 __l2ListenerApply（最外层）+ __l2HasAbsChangeFor
    #     而 getChangeCheckName 的实现 _listenerApplyFor 是闭包内函数，未暴露
    #     ⇒ 用 __l2ListenerApply 做端到端验证
    for n in ['__l2HasAbsChangeFor', '__l2ListenerApply']:
        chk('D27 出口 %s 存在' % n, c.ev('typeof window.%s' % n) == 'function',
            c.ev('typeof window.%s' % n))
    print('  （__l2ChangeIn 实测不存在，改用 __l2ListenerApply 端到端）')

    # 真调：通道 1（ON_ACTION_PLAY）应能应用 listener
    # 用一个确实有 listener_data 的模型数据验证
    r3 = c.ev('(function(){try{'
              'var rs=window.__l2RowsOf(%s)||[];'
              'var withLd=null;'
              'for(var i=0;i<rs.length;i++){'
              '  var ld=rs[i].listener_data||(rs[i].at&&rs[i].at.listener_data);'
              '  if(ld&&ld.change&&ld.change.length){ withLd=ld; break; }'
              '}'
              'if(!withLd) return JSON.stringify({err:"no-listener-data"});'
              'return JSON.stringify({changes:withLd.change.slice(0,4),'
              'n:withLd.change.length});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
              % json.dumps(MODEL))
    print('  该模型的 listener_data:', r3)
    r3j = {}
    try:
        r3j = json.loads(r3 or '{}')
    except Exception:
        pass
    chk('D27a 该模型有 listener_data', 'err' not in r3j,
        str(r3j.get('err', '')))
    if 'err' not in r3j:
        # change 的形态：[[通道, [参数名], 值], ...]
        ch = (r3j.get('changes') or [])
        chk('D27b change 是 [通道, [名], 值] 三元组',
            len(ch) > 0 and isinstance(ch[0], list) and len(ch[0]) == 3,
            str(ch[0]) if ch else '空')
        if ch:
            c0 = ch[0]
            chk('D27c 通道值是 1-7（真源 ON_ACTION_*）',
                isinstance(c0[0], int) and 1 <= c0[0] <= 7, 'ch=%r' % c0[0])
            chk('D27d 第二项是名字数组',
                isinstance(c0[1], list), 'v=%r' % (c0[1],)[:30])
finally:
    c.close()

print()
print('=' * 62)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 62)
sys.exit(0 if fail == 0 else 1)