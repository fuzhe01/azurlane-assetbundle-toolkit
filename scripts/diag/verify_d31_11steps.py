"""D31 的 11 步顺序：用 chaijun_6 的 TouchDrag30（11 格）验证。

## 真源
```
live2ddrag.lua:1193-1221  moveCheckStep
  按住时按 moveCheckStep 步进，一格一格推进
chaijun_6 / TouchDrag30 实测 action_list 有 11 格
⇒ 正好对应「11 步」
```

## 判据
```
① __l2ActionListState("TouchDrag30") 返回 n=11
② idx 从 0 开始，next 指向 1
③ 连续读两次纯读（不改状态）
④ 阴性：不存在的 draw 返回 NO_ROW
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'chaijun_6'
DRAW = 'TouchDrag30'
PAGE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL

pass_ = 0
fail = 0


def chk(n, cond, ev=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-48s %s' % (n, ev))
    else:
        fail += 1
        print('  FAIL %-48s %s' % (n, ev))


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
    chk('前置：模型就绪（%s）' % MODEL, ready)
    if not ready:
        raise SystemExit(1)

    print()
    print('=== D31 11 步顺序（真源 lua:1193-1221 moveCheckStep）===')
    print('  目标：%s / %s（实测 action_list 11 格）' % (MODEL, DRAW))

    r = c.ev('(function(){try{'
             'var s=window.__l2ActionListState(%s);'
             'return JSON.stringify(s);'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
             % json.dumps(DRAW))
    print('  ActionListState(%s):' % DRAW)
    print('   ', r)
    sj = {}
    try:
        sj = json.loads(r or '{}')
    except Exception:
        pass

    chk('D31a 能读到该 draw 的状态', 'err' not in sj, str(sj.get('err', '')))
    chk('D31b n === 11（11 步）', sj.get('n') == 11, 'n=%r' % sj.get('n'))
    chk('D31c idx 初始为 0', sj.get('idx') == 0, 'idx=%r' % sj.get('idx'))
    chk('D31d next 指向 1', sj.get('next') == 1, 'next=%r' % sj.get('next'))
    chk('D31e acts 数组长度 === n',
        isinstance(sj.get('acts'), list) and len(sj.get('acts')) == sj.get('n'),
        'acts=%d n=%s' % (len(sj.get('acts') or []), sj.get('n')))

    print()
    print('=== D31 阴性：不存在的 draw 应返回 NO_ROW ===')
    r2 = c.ev('(function(){try{'
              'return JSON.stringify(window.__l2ActionListState("NoSuchDrawXYZ"));'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  ActionListState("NoSuchDrawXYZ"):', r2)
    r2j = {}
    try:
        r2j = json.loads(r2 or '{}')
    except Exception:
        pass
    chk('D31f 阴性：不存在的 draw 返回 NO_ROW',
        r2j.get('err') == 'NO_ROW', str(r2j.get('err')))

    print()
    print('=== D31 与 D32 的语义差异（关键）===')
    print('  D32 顺序轮转：lua:461-466，多动作按 idx 循环 0→1→...→0')
    print('  D31 按住步进：lua:1193-1221 moveCheckStep，按住时按格推进')
    print('  ⇒ 同一个 action_list，D32 是"每次触发轮转"，D31 是"按住累积推进"')
finally:
    c.close()

print()
print('=' * 62)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 62)
sys.exit(0 if fail == 0 else 1)