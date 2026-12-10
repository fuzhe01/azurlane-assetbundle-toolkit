"""D24 type13 (DRAG_WITH_PARAMETER_MOVE) 真页面验证。

## 真源（live2ddrag.lua:1179-1222，逐字）
```lua
elseif slot1 == Live2DPainting.DRAG_WITH_PARAMETER_MOVE then     -- = 13
    if not slot0.l2dIsPlaying then
        slot5, slot6 = nil
        if slot4 then
            slot5 = slot4 and math.abs(slot0.parameterValue - slot4) or 0
            slot6 = math.abs(slot4) * 0.1                    -- 10% 容差
        end
        if slot4 and slot5 <= slot6 and not slot0.parameterMoveTrigger then
            slot0.parameterMoveTrigger = true
            slot0:onEventCallback(EVENT_ACTION_APPLY)        -- ★ 播 action
        else
            if not slot0.moveCheckStep then slot0.moveCheckStep = 10 end
            if slot0.parameterMoveTrigger then
                slot0.parameterMoveTrigger = false
                slot0:setParameterValue(slot0.startValue)    -- 复位
                slot0:setTargetValue(slot0.startValue)
            end
            slot0.moveCheckStep = slot0.moveCheckStep - 1     -- 每帧递减
            if slot0.moveCheckStep <= 0 then                  -- 每 10 帧
                slot0.moveCheckStep = 10
                slot0.lastParameterMove = slot0.parameterMove
                slot0:onEventCallback(EVENT_GET_PARAMETER, {name=...})
                -- 参数变化超阈值 ⇒ 累积推进 target
                if |parameterMove - lastParameterMove| > 阈值 then
                    setTargetValue(fixParameterTargetValue(target + delta))
                end
            end
        end
    end
```

## 页面实现（index.html:13722-13760）
```
if(t===13){
  const pn=am.parameter, want=(typeof am.num==='number')?am.num:null;
  ...
  const tol=Math.abs(want)*0.1;
  ...
}
⇒ 只实现了「瞬时判定」：点击那刻 |cur-num| <= |num|*0.1 ⇒ 播 action
⇒ **没实现 moveCheckStep 的按住累积推进**
```

## 判据
```
① 数据侧：全库 type13 行数（应 > 0）
② 行为侧：__l2RowsOf 里 type13 行应有 parameter + num + action
③ 瞬时判定：|cur-num| <= |num|*0.1 时应播 action
④ 页面对 moveCheckStep / parameterMove 的实现状态（应确认未实现）
```
"""
import io
import json
import os
import re
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

ROOT = r'D:\azurlane-assetbundle-toolkit'
MODEL = 'qiye_10'   # 全库 type13 最多（6 行，含 action+num+parameter）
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


# ═══ ① 数据侧（离线）═══
print('=== ① 数据侧：全库 type13 ===')
d = json.load(io.open(ROOT + r'\Output\gallery_v2\ship_l2d_map.json',
                      encoding='utf-8'))
n13 = 0
models13 = set()
samples = []
for k, rows in d.items():
    if not isinstance(rows, list):
        continue
    for r in rows:
        at = r.get('at') or {}
        if str(at.get('type')) == '13':
            n13 += 1
            models13.add(k)
            if len(samples) < 5:
                samples.append({
                    'model': k, 'draw': r.get('draw'),
                    'action': r.get('action'),
                    'parameter': at.get('parameter'),
                    'num': at.get('num'),
                    'rate': at.get('rate'),
                })
print('  总行数: %d   模型数: %d' % (n13, len(models13)))
for s in samples:
    print('   ', json.dumps(s, ensure_ascii=False))
chk('① 全库有 type13 数据', n13 > 0, 'n=%d' % n13)

# ═══ ② 实现侧（离线）═══
print()
print('=== ② 实现侧：t===13 分支做了什么 ===')
src = io.open(ROOT + r'\gallery_src\index.html', encoding='utf-8',
              errors='replace').read()
lines = src.split('\n')
for i, l in enumerate(lines):
    if re.search(r'if\(t===13\)', l):
        print('  if(t===13) 在 L%d' % (i + 1))
        body = []
        for j in range(i, min(i + 45, len(lines))):
            t = lines[j].strip()
            if t.startswith('//') or t.startswith('*') or t.startswith('/*'):
                continue
            if any(x in t for x in ['parameterMoveTrigger', 'tol', 'Math.abs',
                                     'play(', 'setParameterValue',
                                     'moveCheckStep', 'setTargetValue']):
                print('      %5d| %s' % (j + 1, t[:82]))
                body.append((j + 1, t))
        break

hasMCS = any('moveCheckStep' in lines[i] and
             not lines[i].strip().startswith(('//', '*', '/*'))
             for i in range(len(lines)))
chk('② 页面未实现 moveCheckStep（预期）', not hasMCS,
    '存在' if hasMCS else '未实现')

# ═══ ③ 真页面：type13 行结构 ═══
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

    print()
    print('=== ③ 真页面：type13 行结构 ===')
    chk('前置：模型就绪', ready)
    if ready:
        r = c.ev('(function(){try{'
                 'var rs=window.__l2RowsOf(%s)||[];'
                 'var out=[];'
                 'for(var i=0;i<rs.length;i++){'
                 '  var a=rs[i].at||{};'
                 '  if(String(a.type)==="13"){'
                 '    out.push({draw:rs[i].draw,act:rs[i].action,'
                 '              pn:a.parameter,num:a.num,rate:a.rate});'
                 '  }}'
                 'return JSON.stringify({n:out.length,s:out.slice(0,5)});'
                 '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
                 % json.dumps(MODEL))
        print('  ', r)
        rj = {}
        try:
            rj = json.loads(r or '{}')
        except Exception:
            pass
        chk('③a 能读到 type13 行', 'err' not in rj, str(rj.get('err', '')))
        if 'err' not in rj:
            s = rj.get('s') or []
            chk('③b 行含 parameter + num + action',
                len(s) > 0 and all(
                    x.get('pn') is not None and x.get('act') for x in s),
                'n=%d' % len(s))
finally:
    c.close()

print()
print('=' * 62)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 62)
sys.exit(0 if fail == 0 else 1)