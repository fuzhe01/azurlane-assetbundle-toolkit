"""验证 rings：__l2ActionListTrace 是事件驱动的，必须先触发多动作区。

## 根因（已确认）
```
__l2ActionListTrace 只在三处**条件分支**内赋值：
  L3175   在 if(_uncond.length>1) 内
  L3215   在 __l2ActionAdvance() 内（需 hit.length>=2 且 _uncond.length>=2）
  L12872  在 if(Array.isArray(_al) && _al.length>1) 内

⇒ 启动时 undefined 是正常的（还没有任何多动作区被触发）
⇒ 必须先播一个多动作区，再读
```

## 判据
```
① 触发前：__l2ActionListTrace === undefined
② 播一个有 action_list.length>1 的 draw
③ 触发后：__l2ActionListTrace 是数组，且 rings 组能读到
④ 阴性：播单动作区（action_list.length<=1）不应产生 trace 条目
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'xiafei_4'   # 有 4 行多动作 action_list（已验证）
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

    print()
    print('=== ① 触发前：__l2ActionListTrace 应 undefined ===')
    before = c.ev('typeof window.__l2ActionListTrace')
    print('  typeof:', before)
    chk('① 触发前 undefined（事件驱动，符合预期）',
        before == 'undefined', before)

    print()
    print('=== ② 找一个 action_list.length>1 的 draw 并播放 ===')
    r = c.ev('(function(){try{'
             'var rs=window.__l2RowsOf(%s)||[];'
             'var cand=[];'
             'for(var i=0;i<rs.length;i++){'
             '  var al=rs[i].action_list;'
             '  if(Array.isArray(al)&&al.length>1){'
             '    cand.push({draw:String(rs[i].draw||""),n:al.length});'
             '  }}'
             'return JSON.stringify({n:cand.length,s:cand.slice(0,5)});'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()'
             % json.dumps(MODEL))
    print('  多动作 draw:', r)
    rj = {}
    try:
        rj = json.loads(r or '{}')
    except Exception:
        pass
    chk('② 找到多动作 draw', (rj.get('n') or 0) > 0, 'n=%r' % rj.get('n'))

    if (rj.get('n') or 0) > 0:
        draw = (rj.get('s') or [{}])[0].get('draw')
        print('  播放:', draw)
        # 用 __l2play 播（会走 fireTrigger 链路）
        rr = c.ev('(function(){try{'
                  'window.__l2play(%s,0);'
                  'return "ok";'
                  '}catch(e){return "EXC:"+String(e).slice(0,50)}})()'
                  % json.dumps(draw))
        print('  __l2play:', rr)
        time.sleep(2.0)

        print()
        print('=== ③ 触发后 ===')
        after = c.ev('(function(){try{'
                     'var v=window.__l2ActionListTrace;'
                     'if(v===undefined) return JSON.stringify({ty:"undefined"});'
                     'return JSON.stringify({ty:Object.prototype.toString.call(v),'
                     'n:Array.isArray(v)?v.length:null,'
                     'last:Array.isArray(v)?v[v.length-1]:null});'
                     '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
        print('  __l2ActionListTrace:', after)
        aj = {}
        try:
            aj = json.loads(after or '{}')
        except Exception:
            pass

        # rings 组能否读到
        rings = c.ev('(function(){try{'
                     'var s=window.__l2HudCollect();'
                     'return JSON.stringify({n:(s.rings||[]).length,'
                     'sample:(s.rings||[]).slice(-2)});'
                     '}catch(e){return "EXC"}})()')
        print('  HUD rings 组:', rings)
        gj = {}
        try:
            gj = json.loads(rings or '{}')
        except Exception:
            pass

        # 🔴 2026-12-10 审核修（P0-1）：
        # ```
        # 原来 chk('③ ...', True, ...) 是**字面 True**，无条件 PASS
        # 另一分支 `gj.get('n') is not None` —— gj['n'] 来自
        #   (s.rings||[]).length，永远是数字，永远 is not None ⇒ 也恒真
        # 且 docstring 声明了「④ 阴性」但文件里根本没有 ④
        # ```
        # 现在改为：③ 只认 advance 标签（与 verify_rings_fire 一致）
        adv_n = c.ev('(function(){try{'
                     'var v=window.__l2ActionListTrace;'
                     'if(!Array.isArray(v)) return "0";'
                     'var a=v.filter(function(x){return Array.isArray(x)&&x[4]==="advance"});'
                     'return String(a.length);}catch(e){return "-1"}})()')
        try:
            adv_n = int(adv_n)
        except Exception:
            adv_n = -1
        print('  advance 标签条数:', adv_n)
        chk('③ 有 advance 标签（证明真的播了，不是只查配置）', adv_n > 0,
            'advance=%r' % adv_n)

        # ④ 阴性：补上 docstring 声明但实际缺失的这一条
        #   用哨兵法：写一条哨兵，触发单动作区（不该产生 advance），
        #   断言「哨兵仍在 且 advance 条数未增」
        c.ev('(function(){try{'
             'window.__l2ActionListTrace=[["__SENTINEL__",-1,-1,"","advance"]];'
             'return 1}catch(e){return 0}})()')
        mono = c.ev('(function(){try{'
                    'var rs=window.__l2RowsOf(%s)||[];'
                    'for(var i=0;i<rs.length;i++){'
                    '  var al=rs[i].action_list;'
                    '  if(Array.isArray(al)&&al.length<=1){'
                    '    return String(rs[i].draw||"");'
                    '  }}return ""}catch(e){return ""}})()'
                    % json.dumps(MODEL))
        print('  单动作区（阴性样本）:', mono or '（无）')
        if mono:
            c.ev('(function(){try{window.__l2FireTrigger(%s,0);return 1}'
                 'catch(e){return 0}})()' % json.dumps(mono))
            time.sleep(0.5)
        post = c.ev('(function(){try{'
                    'var v=window.__l2ActionListTrace||[];'
                    'var sent=v.some(function(x){return Array.isArray(x)&&x[0]==="__SENTINEL__"});'
                    'var adv=v.filter(function(x){return Array.isArray(x)&&x[4]==="advance"});'
                    'return JSON.stringify({hasSent:sent,adv:adv.length});'
                    '}catch(e){return JSON.stringify({err:"x"})}})()')
        print('  阴性结果:', post)
        pj2 = {}
        try:
            pj2 = json.loads(post or '{}')
        except Exception:
            pass
        chk('④ 阴性：哨兵仍在且未新增 advance',
            pj2.get('hasSent') is True and pj2.get('adv') == 1,
            'hasSent=%r adv=%r' % (pj2.get('hasSent'), pj2.get('adv')))
finally:
    c.close()

print()
print('=' * 64)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 64)
sys.exit(0 if fail == 0 else 1)