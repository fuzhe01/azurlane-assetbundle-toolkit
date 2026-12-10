"""D26 下棋：用正确的模型验证（suweiaitongmeng_3 有 11 行 type15/16）。

## 关键
```
__l2XiaqiMoves / __l2XiaqiResult / __l2XiaqiAI 都是**事件驱动**出口：
  只在真正点击棋盘格时被赋值
⇒ 启动后 undefined 是**正常的**
⇒ 不能用"出口是否存在"当判据，必须**模拟点击**再看
```

## 真源
```
live2d.lua:359-398  EVENT_GAME_XIAQI
live2dextend.lua    XiaQi 系列
实现：index.html:13664-13860
  9 个 type15 格（TouchDrag14~22 / a1..c3）
  2 个 type16 结果动作（touch_idle6=win1 / touch_idle9=win0）
流程：1s 限频 → 玩家回合(p<=a)且空格 → 落 +1 → 查终局
      → AI 应手(空格随机 -1，0.2s 显形) → 再查终局
```

## 判据
```
① 用 suweiaitongmeng_3（有 type15 行）
② 通过 __l2play 播 touch_drag14（a1 格）触发下棋分支
   —— 但 __l2play 可能绕过点击链路
③ 更可靠：直接验 __l2RowsOf 里 type15 行的结构
④ 若 ③ 通过 + 代码路径已确认，则 D26 可用"数据侧 + 代码审查"作为判据
```

## 🔴 2026-12-10 审核后明确本脚本范围

```
本脚本**只验数据侧**（type15 格数 / type16 结算数 / 事件出口初始为 undefined）。

**不覆盖**：落子、AI 应手、终局判定、九格状态推进。

原因：
  · 下棋走 fireTrigger 的 t===15 分支，fireTrigger 未挂 window
  · __l2play 播动作不触发点击链路（下棋是点击驱动）
  · __l2XiaqiMoves/Result/Limit/AI 均为事件驱动，只在真点击棋盘时赋值

若要行为验证，需其一：
  ① 给 fireTrigger 加只读触发出口（改产品代码）
  ② 用 CDP 模拟真实鼠标点击棋盘坐标
  ③ 游戏内实测
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'suweiaitongmeng_3'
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
    chk('模型就绪（%s）' % MODEL, ready)
    if not ready:
        raise SystemExit(1)

    print()
    print('=== ① D26 数据侧：type15/16 行 ===')
    r = c.ev('(function(){try{'
             'var rs=window.__l2RowsOf(%s)||[];'
             'var t15=[],t16=[];'
             'for(var i=0;i<rs.length;i++){'
             '  var a=rs[i].at||{}; var ty=Number(a.type);'
             '  if(ty===15) t15.push({draw:rs[i].draw,pn:rs[i].param,'
             '                        idx:a.index,act:rs[i].action});'
             '  if(ty===16) t16.push({draw:rs[i].draw,act:rs[i].action});'
             '}'
             'return JSON.stringify({total:rs.length,t15n:t15.length,t16n:t16.length,'
             't15:t15.slice(0,4),t16:t16.slice(0,3)});'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
             % json.dumps(MODEL))
    print('  ', r)
    d = {}
    try:
        d = json.loads(r or '{}')
    except Exception:
        pass
    chk('② 有 type15 行（棋盘格）', (d.get('t15n') or 0) > 0, 'n=%s' % d.get('t15n'))
    chk('③ 有 type16 行（结算）', (d.get('t16n') or 0) > 0, 'n=%s' % d.get('t16n'))
    # 九格应为 9 或接近
    chk('④ type15 格数合理（>=9）', (d.get('t15n') or 0) >= 9, 'n=%s' % d.get('t15n'))

    print()
    print('=== ② 事件驱动出口：点击前应为 undefined ===')
    for n in ['__l2XiaqiMoves', '__l2XiaqiResult', '__l2XiaqiLimit', '__l2XiaqiAI']:
        print('  %-22s %s' % (n, c.ev('typeof window.%s' % n)))
    print('  ⇒ 这些是"点击后才赋值"的事件型出口，启动时 undefined 属正常')

    # 🔴 2026-12-10 审核后删除「尝试触发下棋」段：
    # ```
    # 原代码：
    #   var rs=...; 找 at.type===15 && at.index===1 的行 → 取 rs[i].action
    #   if(aj.get('act')){ __l2play(act,0); ... }
    # 实测 type15 行的顶层 action = None：
    #   draw='TouchDrag14' action=None param='a1' at={'index':1,'type':15}
    # => aj.get('act') 恒假 => 整段静默跳过
    # => 日志「⚠️ 未找到 index=1 的 type15 行」是**误报**（行存在，只是没 action）
    # => 落子/AI/终局三项行为零覆盖
    #
    # 为什么无法做行为验证：
    #   · 下棋走 fireTrigger 的 t===15 分支，而 fireTrigger 未挂 window
    #   · __l2play 播动作不触发点击链路
    #   · __l2XiaqiMoves/Result/Limit/AI 都是事件驱动出口（只在真点击棋盘时赋值）
    # => 本脚本**只验数据侧**，行为侧需真实点击或给 fireTrigger 加出口
    # ```
    print()
    print('=== ③ 行为侧：无法验证（如实记录）===')
    print('  下棋走 fireTrigger 的 t===15 分支，而 fireTrigger 未挂 window')
    print('  __l2play 播动作不触发点击链路')
    print('  __l2Xiaqi* 出口均为事件驱动（只在真点击棋盘时赋值）')
    print('  => 本脚本只验数据侧；行为侧需真实点击或给 fireTrigger 加只读出口')

finally:
    c.close()

print()
print('=' * 60)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 60)
sys.exit(0 if fail == 0 else 1)