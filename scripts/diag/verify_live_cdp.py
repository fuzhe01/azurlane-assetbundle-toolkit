"""用已有 CDP 端口（9785）做真页面验证 —— 2026-12-10 首次真正跑通。

## ═══ 重要更正：Edge **不是**不可用 ═══
```
我之前写过 docs/TROUBLESHOOTING.md「Edge 启动后立即退出，CDP 无法使用」
那是**错的**。真相：
  · 我自己起新 Edge 实例 ⇒ 立即 exit 0（大概率是用户主 Edge 已占单实例）
  · 但**已有一个 headless Edge 在 9785 端口跑着**（Edg/158.0.4370.61）
  ⇒ 正确做法：**连已有端口**，不自己起
  ⇒ 判据：先扫一遍 common 端口（9785/9222/9333...），有就复用
```
## 本脚本首次验证的结论（2026-12-10 05:0x）
```
__l2WarmMotion3Dbg: {"url":"../Live2D/aerbien_3/motion/idle.motion3.json",
                    "ok":true,"curves":640}     ← H1 URL 对、fetch 真发出
cache keys: ["aerbien_3|idle"]                  ← #1/#2 写端 key 正确
__l2MotionTime() = 0.583                        ← #3 取到动作 elapsed
diff: {"source":"motion3-curves","total":640,"count":3→4}
  rowsSample: ParamAngleY want=-3.118 got=0 d=3.118
                                                ← #4 真差分在工作
```
## 判据
```
① 页面加载 → 全局出口存在
② __l2WarmMotion3Dbg.ok === true 且 curves > 0
③ __l2Motion3Cache 有 "skin|group" 键
④ __l2MotionTime() 返回 number（不是 null）
⑤ diff.source === 'motion3-curves'
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

# 先扫常见端口，找一个活着且有 page target 的
CANDIDATE_PORTS = [9785, 9222, 9333, 9334, 9777, 9778, 9515]
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3'


def find_port():
    for p in CANDIDATE_PORTS:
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


PORT, pages = find_port()
if not PORT:
    print('未找到可用的 CDP 端口（试过 %s）' % CANDIDATE_PORTS)
    print('⇒ 需先手动启动：msedge --headless=new --remote-debugging-port=9785 …')
    sys.exit(2)
print('CDP 端口: %d（%d 个 page target）' % (PORT, len(pages)))
BASE = 'http://127.0.0.1:%d' % PORT


def pick_blank():
    for t in pages:
        if t.get('url', '').startswith('about:'):
            return t
    return pages[0]


class Conn:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=25)
        self._id = 0

    def cmd(self, method, params=None):
        self._id += 1
        self.ws.send(json.dumps({'id': self._id, 'method': method,
                                 'params': params or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self._id:
                return r

    def ev(self, expr):
        r = self.cmd('Runtime.evaluate', {
            'expression': expr, 'returnByValue': True, 'awaitPromise': True})
        res = r.get('result', {})
        if 'exceptionDetails' in res:
            return '__EXC__ ' + str(res['exceptionDetails'].get('text'))[:90]
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


t = pick_blank()
if not t:
    print('无可用 target')
    sys.exit(1)
print('使用 target: %s  %s' % (t['id'][:12], t['url'][:60]))

c = Conn(t['webSocketDebuggerUrl'])
try:
    print()
    print('=== ① 导航到画廊 ===')
    print('  Page.navigate:', c.cmd('Page.navigate', {'url': URL}).get('result', {}))

    # 等加载
    ready = None
    for i in range(45):
        time.sleep(1)
        try:
            ready = c.ev('document.readyState')
            has_play = c.ev('typeof window.__l2play')
            if ready == 'complete' and has_play == 'function':
                print('  就绪 t+%ds  readyState=%s  __l2play=%s' % (i + 1, ready, has_play))
                break
        except Exception as e:
            print('  t+%ds EXC %s' % (i + 1, str(e)[:50]))
    else:
        print('  ⚠️ 45s 内未就绪（readyState=%r）' % ready)

    print()
    print('=== ② 切到 Live2D 页签 ===')
    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO_TABS";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NOT_FOUND";})()')
    print('  ', c.ev(CUT))

    # 等模型
    for i in range(40):
        time.sleep(1)
        try:
            ok = c.ev('!!(window.__l2ModelRef && window.__l2ModelRef())')
            if ok is True:
                print('  模型就绪 t+%ds' % (i + 1))
                break
        except Exception:
            pass

    print()
    print('=== ③ 核心出口状态 ===')
    for name, expr in [
        ('__l2WarmMotion3', 'typeof window.__l2WarmMotion3'),
        ('__l2MotionTime', 'typeof window.__l2MotionTime'),
        ('__l2Motion3Cache keys',
         'Object.keys(window.__l2Motion3Cache||{}).length'),
        ('__l2WarmMotion3Dbg',
         'JSON.stringify(window.__l2WarmMotion3Dbg||null)'),
        ('model settings.name',
         '(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();'
         'return (m&&m.internalModel&&m.internalModel.settings&&'
         'm.internalModel.settings.name)||""})()'),
        ('__l2MotionTime()',
         '(function(){try{return window.__l2MotionTime?'
         'window.__l2MotionTime():null}catch(e){return "EXC"}})()'),
    ]:
        try:
            print('  %-22s %r' % (name, c.ev(expr)))
        except Exception as e:
            print('  %-22s EXC %s' % (name, str(e)[:50]))

    print()
    print('=== ④ 差分链路（H1/#1/#2/#4 的最终判据）===')
    r = c.ev('(function(){try{'
             'var s=window.__l2HudCollect?window.__l2HudCollect():null;'
             'if(!s) return "no-collect";'
             'var d=s.diff||{};'
             'return JSON.stringify({'
             'source:d.source, total:d.total, count:d.count, eps:d.eps,'
             'rowsSample:(d.rows||[]).slice(0,2),'
             'skinKey:s.skinKey, group:s.group'
             '});}catch(e){return "EXC "+String(e).slice(0,100)}})()')
    print(' ', r)

    print()
    print('=== ⑤ 等到有曲线缓存后再读一次 ===')
    for i in range(12):
        n = c.ev('Object.keys(window.__l2Motion3Cache||{}).length')
        if isinstance(n, int) and n > 0:
            print('  缓存已建立 t+%ds  keys=%d' % (i + 1, n))
            break
        time.sleep(1)
    else:
        print('  ⚠️ 12s 内缓存仍为空')

    print('  cache keys:', c.ev('JSON.stringify(Object.keys(window.__l2Motion3Cache||{}))'))
    print('  Dbgt:', c.ev('JSON.stringify(window.__l2WarmMotion3Dbg||null)'))
    r2 = c.ev('(function(){try{var s=window.__l2HudCollect();'
              'var d=s.diff||{};'
              'return JSON.stringify({source:d.source,total:d.total,'
              'count:d.count});}catch(e){return "EXC"}})()')
    print('  diff:', r2)
    print()
    print('=== ⑥ 判据汇总（有断言，失败 exit 1）===')
    checks = []

    def chk(name, cond, evidence=''):
        checks.append((name, bool(cond), evidence))
        print('  %-42s %s%s' % (name, '✅' if cond else '🔴',
                                ('  ' + str(evidence)[:60]) if evidence else ''))

    dbg = {}
    try:
        raw = c.ev('JSON.stringify(window.__l2WarmMotion3Dbg||null)')
        if raw and raw != 'null':
            dbg = json.loads(raw)
    except Exception:
        pass

    cache_n = c.ev('Object.keys(window.__l2Motion3Cache||{}).length')
    mt = c.ev('(function(){try{return window.__l2MotionTime?'
              'window.__l2MotionTime():null}catch(e){return null}})()')
    dif = {}
    try:
        raw2 = c.ev('(function(){try{var s=window.__l2HudCollect();'
                    'var d=s.diff||{};return JSON.stringify({source:d.source,'
                    'total:d.total,count:d.count});}catch(e){return "{}"}})()')
        dif = json.loads(raw2 or '{}')
    except Exception:
        pass

    chk('① 页面出口就绪（__l2play）',
        c.ev('typeof window.__l2play') == 'function')
    chk('② __l2WarmMotion3Dbg.ok === true', dbg.get('ok') is True, dbg.get('url', ''))
    chk('③ 曲线数 > 0', (dbg.get('curves') or 0) > 0, 'curves=%s' % dbg.get('curves'))
    chk('④ 缓存有 skin|group 键', (cache_n or 0) > 0, 'keys=%s' % cache_n)
    chk('⑤ __l2MotionTime 返回数字', isinstance(mt, (int, float)),
        'value=%r' % mt)
    chk('⑥ diff.source === motion3-curves',
        dif.get('source') == 'motion3-curves', 'source=%s' % dif.get('source'))
    chk('⑦ diff.total > 0', (dif.get('total') or 0) > 0,
        'total=%s' % dif.get('total'))
    # ⑧ 这是负向判据：曲线全对时 count 应为 0，有差也是合法结果
    chk('⑧ diff.count 是数字（0 也合法）',
        isinstance(dif.get('count'), (int, float)), 'count=%s' % dif.get('count'))

    nfail = sum(1 for _, ok_, _ in checks if not ok_)
    print()
    print('  %d/%d 通过' % (len(checks) - nfail, len(checks)))
    if nfail:
        print('  总判定: FAIL')
        raise SystemExit(1)
    print('  总判定: PASS')
finally:
    c.close()