"""批 14-4：交互点/参数/联动 三组的载荷级判据。

## 三组结构（实测）
```
tap       = {areas: [{draw, kind, param, circle, type, onScreen, cx, cy, why, err}, ...]}
            aerbien_3: 25 个区；cx/cy 为 null（未采样）
paramList = {list: [{id, min, max, def}, ...], count}
            aerbien_3: 759 个参数
override  = {list: [], count: 0}   ← 注入层，默认空
```

## 判据（载荷级 + 阴性）
```
tap：
  ① areas 长度 > 0
  ② 每个 area 必含 draw + kind
  ③ 阴性：不做点击时 cx/cy 应为 null（未采样）
  ④ 载荷：onScreen 是布尔（不是 undefined）

paramList：
  ⑤ list 长度与 core.getParameterCount() 一致
  ⑥ 每项含 id/min/max/def 四字段
  ⑦ 阴性：不存在的参数名不在 list 里

override（注入层）：
  ⑧ 默认 list 为空、count=0
  ⑨ 真调 paramOverride.set 后 count 变 1（成对）
  ⑩ 阴性：remove 不存在的 id 应无变化
  ⑪ clear 后 count 归 0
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

pass_ = 0
fail = 0


def chk(n, cond, ev=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-52s %s' % (n, ev))
    else:
        fail += 1
        print('  FAIL %-52s %s' % (n, ev))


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
            if c.ev('typeof window.__l2HudCollect') == 'function' and \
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

    # ═══ tap 组 ═══
    print()
    print('=== tap 组（交互点）===')
    r = c.ev('(function(){try{'
             'var s=window.__l2HudCollect();'
             'var t=s.tap||{};'
             'var a=t.areas||[];'
             'var hasDraw=a.every(function(x){return typeof x.draw==="string"&&x.draw});'
             'var hasKind=a.every(function(x){return typeof x.kind==="string"});'
             'var allNullXY=a.every(function(x){return x.cx===null&&x.cy===null});'
             'var onScreenBool=a.every(function(x){return typeof x.onScreen==="boolean"});'
             'return JSON.stringify({n:a.length,hasDraw:hasDraw,hasKind:hasKind,'
             'allNullXY:allNullXY,onScreenBool:onScreenBool,sample:a[0]||null});'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print(' ', r)
    tj = {}
    try:
        tj = json.loads(r or '{}')
    except Exception:
        pass
    chk('tap① areas 长度 > 0', (tj.get('n') or 0) > 0, 'n=%r' % tj.get('n'))
    chk('tap② 每个 area 含 draw', tj.get('hasDraw') is True)
    chk('tap③ 每个 area 含 kind', tj.get('hasKind') is True)
    chk('tap④ onScreen 是布尔（不是 undefined）', tj.get('onScreenBool') is True)
    chk('tap⑤ 未点击时 cx/cy 全为 null（未采样）', tj.get('allNullXY') is True)

    # ═══ paramList 组 ═══
    print()
    print('=== paramList 组（参数清单）===')
    r2 = c.ev('(function(){try{'
              'var s=window.__l2HudCollect();'
              'var p=s.paramList||{};'
              'var L=p.list||[];'
              'var m=window.__l2ModelRef&&window.__l2ModelRef();'
              'var core=m&&m.internalModel&&m.internalModel.coreModel;'
              'var coreN=(core&&core.getParameterCount)?core.getParameterCount():-1;'
              'var fieldsOk=L.length>0&&L.every(function(x){'
              '  return typeof x.id==="string"&&typeof x.min==="number"'
              '      &&typeof x.max==="number"&&typeof x.def==="number";});'
              'return JSON.stringify({n:L.length,coreN:coreN,fieldsOk:fieldsOk,'
              'first:L[0]||null});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print(' ', r2)
    pj = {}
    try:
        pj = json.loads(r2 or '{}')
    except Exception:
        pass
    chk('paramList① list 长度 > 0', (pj.get('n') or 0) > 0, 'n=%r' % pj.get('n'))
    chk('paramList② list 长度 === core.getParameterCount()',
        pj.get('n') == pj.get('coreN'),
        'list=%r core=%r' % (pj.get('n'), pj.get('coreN')))
    chk('paramList③ 每项含 id/min/max/def 四字段',
        pj.get('fieldsOk') is True)

    # 阴性：不存在的参数名不在 list 里
    neg = c.ev('(function(){try{'
               'var s=window.__l2HudCollect();'
               'var L=(s.paramList||{}).list||[];'
               'var bad=L.filter(function(x){return x.id==="NoSuchParamXYZ";});'
               'return JSON.stringify({n:bad.length});'
               '}catch(e){return JSON.stringify({err:"x"})}})()')
    nj = {}
    try:
        nj = json.loads(neg or '{}')
    except Exception:
        pass
    chk('paramList④ 阴性：不存在的参数名不在 list', nj.get('n') == 0, 'n=%r' % nj.get('n'))

    # ═══ override 组（注入层）═══
    print()
    print('=== override 组（注入层，成对判据）===')
    r3 = c.ev('(function(){try{'
              'var s=window.__l2HudCollect();'
              'var o=s.override||{};'
              'return JSON.stringify({n0:(o.list||[]).length,c0:o.count});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  初始:', r3)
    oj = {}
    try:
        oj = json.loads(r3 or '{}')
    except Exception:
        pass
    chk('override① 默认 list 为空且 count=0',
        (oj.get('n0') or 0) == 0 and (oj.get('c0') or 0) == 0,
        str(oj))

    # 取一个真实参数 id
    pid = c.ev('(function(){try{'
               'var s=window.__l2HudCollect();'
               'var L=(s.paramList||{}).list||[];'
               'return L.length?L[0].id:"";'
               '}catch(e){return ""}})()')
    print('  用参数:', pid)

    r4 = c.ev('(function(){try{'
              'var d=window.L2DHudData;'
              'if(!d||!d.paramOverride) return JSON.stringify({err:"no-api"});'
              'var ov=d.paramOverride;'
              'var setOk=ov.set(%s, 1.5);'
              'var s1=window.__l2HudCollect();'
              'var e1={n:(s1.override.list||[]).length,c:s1.override.count};'
              'var rmOk=ov.remove("NoSuchParamXYZ");'
              'var s2=window.__l2HudCollect();'
              'var e2={n:(s2.override.list||[]).length,c:s2.override.count};'
              'ov.clear();'
              'var s3=window.__l2HudCollect();'
              'var e3={n:(s3.override.list||[]).length,c:s3.override.count};'
              'return JSON.stringify({setOk:setOk,e1:e1,rmOk:rmOk,e2:e2,e3:e3});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,70)})}})()'
              % json.dumps(pid))
    print('  set/remove/clear 序列:', r4)
    r4j = {}
    try:
        r4j = json.loads(r4 or '{}')
    except Exception:
        pass

    if 'err' in r4j:
        print('  ⚠️ paramOverride 不可用:', r4j.get('err'))
        chk('override② set 后 count 变 1', False, 'API 不可用')
    else:
        chk('override② set 后 count 变 1',
            (r4j.get('e1') or {}).get('c') == 1, str(r4j.get('e1')))
        chk('override③ 阴性：remove 不存在的 id 无变化',
            (r4j.get('e2') or {}).get('c') == (r4j.get('e1') or {}).get('c'),
            'before=%r after=%r' % ((r4j.get('e1') or {}).get('c'),
                                    (r4j.get('e2') or {}).get('c')))
        chk('override④ clear 后 count 归 0',
            (r4j.get('e3') or {}).get('c') == 0, str(r4j.get('e3')))
finally:
    c.close()

print()
print('=' * 66)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 66)
sys.exit(0 if fail == 0 else 1)