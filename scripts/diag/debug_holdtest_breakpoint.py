"""用 CDP Debugger 断点定位 __l2Type3HoldTest 为何 undefined。

## 为什么用断点而不是读代码
```
上一轮我靠读缩进推断"执行流到不了 L12532"，结果：
  · 改了 var 作用域 ⇒ 从"存在但抛错"变成"彻底不存在"（更糟）
  · 自制括号扫描器报 depth=-1，但 HEAD 同样 -1（扫描器缺陷）
⇒ 必须用 Debugger 实测

## 方法
```
① Debugger.enable
② Debugger.setBreakpointByUrl 在 L12532（1-based）下断点
③ reload + 切 tab
④ 看 Debugger.paused 是否触发
   · 触发 ⇒ 执行到了，问题在赋值之后
   · 不触发 ⇒ 执行流确实没到，需查为什么
⑤ 同时在各关键行下多个断点，看最后一个触发的是哪行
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
PAGE_PATH = '/gallery_v2/index.html'

# 要下断点的行（1-based，index.html）
BREAK_LINES = [
    (12287, '__l2ClickCdState 赋值'),
    (12362, '__l2ApplyDownTarget 赋值'),
    (12523, 'ticker.add(_type3HoldTick)'),
    (12532, '__l2Type3HoldTest 赋值'),
    (12538, 'HoldTest 内部 return'),
    (5043, '__l2ChainModel 赋值（已知可用，作对照）'),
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
        self.ws = websocket.create_connection(u, timeout=40)
        self._id = 0
        self.events = []      # 收集非 id 应答的事件

    def send(self, m, p=None):
        self._id += 1
        mid = self._id
        self.ws.send(json.dumps({'id': mid, 'method': m, 'params': p or {}}))
        return mid

    def wait_for(self, mid, collect_events=True):
        """等指定 id 的应答，期间收到的事件存进 self.events。"""
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == mid:
                return r
            if collect_events and 'method' in r:
                self.events.append(r)

    def cmd(self, m, p=None):
        mid = self.send(m, p)
        return self.wait_for(mid)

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
    print('无 CDP target')
    sys.exit(2)
print('CDP %d  target %s' % (port, t['id'][:12]))

c = Conn(t['webSocketDebuggerUrl'])
try:
    print()
    print('=== ① Debugger.enable + 下断点 ===')
    print('  enable:', 'ok' if c.cmd('Debugger.enable').get('result') is not None else 'fail')
    c.cmd('Page.enable')

    bp_ids = []
    for line, desc in BREAK_LINES:
        r = c.cmd('Debugger.setBreakpointByUrl', {
            'lineNumber': line - 1,        # CDP 是 0-based
            'urlRegex': r'gallery_v2/index\.html.*',
        })
        res = r.get('result', {})
        locs = res.get('locations') or []
        bid = res.get('breakpointId')
        bp_ids.append((line, desc, bid, len(locs)))
        print('  L%-6d %-28s id=%s locations=%d'
              % (line, desc, (bid or '')[-12:], len(locs)))
        if not locs:
            print('         ⚠️ 该行没有可解析位置（可能不在脚本内/行号偏移）')

    print()
    print('=== ② reload 并切 tab ===')
    c.cmd('Page.navigate', {'url': PAGE + '&t=' + str(int(time.time()))})

    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NF";})()')

    hits = {}
    deadline = time.time() + 60
    tab_clicked = False
    while time.time() < deadline:
        # 非阻塞检查事件（用极短 timeout 的 recv）
        try:
            c.ws.settimeout(0.4)
            r = json.loads(c.ws.recv())
        except Exception:
            r = None
        finally:
            try:
                c.ws.settimeout(40)
            except Exception:
                pass

        if r and r.get('method') == 'Debugger.paused':
            params = r.get('params', {})
            frames = params.get('callFrames') or []
            if frames:
                f0 = frames[0]
                loc = f0.get('location', {})
                ln = loc.get('lineNumber', -1) + 1
                hits[ln] = hits.get(ln, 0) + 1
                print('  ⏸ 断点命中 L%d  fn=%s' % (ln, f0.get('functionName') or '(anon)'))
            # 立刻继续，不然会卡住
            c.cmd('Debugger.resume')
            continue

        # 时间过半还没切 tab，切一次
        if not tab_clicked:
            st = c.ev('typeof window.__l2play')
            if st == 'function':
                print('  __l2play 已存在，切 tab')
                c.ev(CUT)
                tab_clicked = True
            elif time.time() > deadline - 40:
                print('  兜底切 tab')
                c.ev(CUT)
                tab_clicked = True
        else:
            if c.ev('typeof window.__l2play') == 'function':
                # 就绪后再多等一会收集断点
                time.sleep(4)
                break

    print()
    print('=== ③ 断点命中汇总 ===')
    for line, desc in BREAK_LINES:
        n = hits.get(line, 0)
        mark = '✅ 命中' if n else '— 未命中'
        print('  L%-6d %-28s %s%s' % (line, desc, mark, ('  ×%d' % n) if n else ''))

    print()
    print('=== ④ 出口实际状态 ===')
    for name in ['__l2ChainModel', '__l2ClickCdState', '__l2ApplyDownTarget',
                 '__l2Type3HoldTest', '__l2T3Dbg']:
        print('  %-24s %s' % (name, c.ev('typeof window.%s' % name)))

    c.cmd('Debugger.disable')
finally:
    c.close()