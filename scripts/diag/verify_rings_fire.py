"""用 __l2FireTrigger 验证 rings（走真实门控链，能产生 __l2ActionListTrace）。

## 为什么 __l2play 不行
```
__l2play 是「直接播动作」，绕过 fireTrigger 的 type 分派
而 __l2ActionListTrace 只在 fireTrigger 的多动作分支里写
⇒ 必须用 __l2FireTrigger(name) 才走那条路
```

## __l2FireTrigger 签名（index.html:13882）
```
window.__l2FireTrigger = (name, heldMs) => { ... }
  走完整门控链（冷却/ignore/react/gate），结果反映真实行为
```

## 判据
```
① 触发前 trace undefined
② __l2FireTrigger(多动作draw) 触发
③ 触发后 trace 出现内容，HUD rings 组能读到
④ 阴性：触发不存在的 draw → 不应产生 trace
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

# 🔴 2026-12-10 审核修（P0-2）：换夹具
# ```
# xiafei_4 结构性不可达：
#   · 4 个多动作 draw 全是 type=3 ⇒ 松手分支 return false ⇒ ret.ok 恒 false
#   · __l2ActionAdvance 要求「同一 draw 在 ACTION_MAP 里 ≥2 行且 ≥2 条非条件」
#     （index.html:3207-3209），而 xiafei_4 的 4 个 draw 各只占 1 行
#     ⇒ advance 结构性不可达
# 可达样本（离线扫全库）：
#   ankelelqi_4 / touchdrag5  type=2  2 行  action=touch_drag5
# ```
MODEL = 'ankeleiqi_4'   # 同 draw 2 行 + type=2 + action 非空 ⇒ ②③ 可达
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
            # 🔴 2026-12-10 审核修：补 __l2Behavior(skinKey) 检查
            #   zones/carried 依赖异步 loadL2dBehavior，不含它会在冷启动读到 0
            if c.ev('typeof window.__l2HudCollect') == 'function' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True and \
               c.ev('(function(){try{var s=window.__l2HudCollect();'
                    'return !!(s&&window.__l2Behavior&&window.__l2Behavior(s.skinKey))}'
                    'catch(e){return false}})()') is True:
                ready = True
                break
        except Exception:
            pass
        if i == 10 and not ready:
            c.ev(CUT)
    chk('前置：模型就绪（%s）' % MODEL, ready)
    if not ready:
        raise SystemExit(1)

    chk('__l2FireTrigger 可用',
        c.ev('typeof window.__l2FireTrigger') == 'function',
        c.ev('typeof window.__l2FireTrigger'))

    print()
    print('=== ① 清空 trace + 确认初始 undefined ===')
    c.ev('(function(){try{delete window.__l2ActionListTrace;return 1}'
         'catch(e){window.__l2ActionListTrace=undefined;return 2}})()')
    print('  typeof:', c.ev('typeof window.__l2ActionListTrace'))

    print()
    print('=== ② 用 __l2FireTrigger 触发多动作区 ===')
    r = c.ev('(function(){try{'
             'var rs=window.__l2RowsOf(%s)||[];'
             'var cands=[];'
             'for(var i=0;i<rs.length;i++){'
             '  var al=rs[i].action_list;'
             '  if(Array.isArray(al)&&al.length>1){'
             '    cands.push(String(rs[i].draw||""));'
             '  }}'
             'if(!cands.length) return JSON.stringify({err:"no-multi"});'
             'var out=[];'
             'for(var k=0;k<Math.min(3,cands.length);k++){'
             '  try{ out.push({draw:cands[k], ret:window.__l2FireTrigger(cands[k],0)}); }'
             '  catch(e){ out.push({draw:cands[k], err:String(e).slice(0,40)}); }'
             '}'
             'return JSON.stringify(out);'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
             % json.dumps(MODEL))
    print('  触发结果:', r)
    rj = []
    try:
        rj = json.loads(r or '[]')
    except Exception:
        pass
    # 🔴 2026-12-10 审核修：原来只判 len(rj)>0（候选非空），
    #   实测 3 条触发全报 "TypeError: __l2FireTrigger is not..." 仍打 ok
    #   ⇒ 改为「至少一条 ret 解析出 ok===true」
    def _parse_ret(x):
        try:
            v = x.get('ret')
            if isinstance(v, str):
                return json.loads(v)
            return v or {}
        except Exception:
            return {}
    _okcnt = sum(1 for x in (rj if isinstance(rj, list) else [])
                 if _parse_ret(x).get('ok') is True)
    print('  ret 里 ok===true 的条数:', _okcnt)
    chk('② 至少一条触发成功（ret.ok===true）', _okcnt > 0,
        'ok=%d / %d' % (_okcnt, len(rj) if isinstance(rj, list) else 0))

    time.sleep(1.0)

    print()
    print('=== ③ 触发后 trace / rings ===')
    after = c.ev('(function(){try{'
                 'var v=window.__l2ActionListTrace;'
                 'if(v===undefined) return JSON.stringify({ty:"undefined"});'
                 'return JSON.stringify({ty:Object.prototype.toString.call(v),'
                 'n:Array.isArray(v)?v.length:null,'
                 'last:Array.isArray(v)&&v.length?v[v.length-1]:null});'
                 '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  __l2ActionListTrace:', after)
    aj = {}
    try:
        aj = json.loads(after or '{}')
    except Exception:
        pass

    rings = c.ev('(function(){try{'
                 'var s=window.__l2HudCollect();'
                 'return JSON.stringify({n:(s.rings||[]).length,'
                 'sample:(s.rings||[]).slice(-2)});'
                 '}catch(e){return "EXC"}})()')
    print('  HUD rings:', rings)
    gj = {}
    try:
        gj = json.loads(rings or '{}')
    except Exception:
        pass

    # 🔴 2026-12-10 审核修：原来只看 trace 非空，
    #   但只读路径（:3175 read / :12872 read_al）也写 trace
    #   ⇒ 分不清"真播了"与"只是查了一下配置"
    #   ⇒ 改为只认 advance 标签（index.html:3215，播放成功后写）
    advs = c.ev('(function(){try{'
                'var v=window.__l2ActionListTrace;'
                'if(!Array.isArray(v)) return "0";'
                'var a=v.filter(function(x){return Array.isArray(x)&&x[4]==="advance"});'
                'return String(a.length);'
                '}catch(e){return "-1"}})()')
    try:
        advn = int(advs)
    except Exception:
        advn = -1
    print('  advance 标签条数:', advn, '（read/read_al 不计）')
    chk('③ 有 advance 标签（证明真的播了，不是只查配置）', advn > 0,
        'advance=%r' % advn)

    print()
    print('=== ④ 阴性：触发不存在的 draw（用哨兵防恒绿）===')
    # 🔴 2026-12-10 审核修：原来先 delete trace 再断言 undefined ⇒ 恒绿
    #   （删除后本来就是 undefined，任何失败路径都不会写）
    #   改为：先写入一条**哨兵**，触发不存在区后断言「哨兵仍在、长度未增」
    #   ⇒ 若 __l2FireTrigger 错误地对不存在的区写 trace，长度会增加 ⇒ 会红
    c.ev('(function(){try{'
         'window.__l2ActionListTrace=[["__SENTINEL__",-1,-1,"","advance"]];'
         'return 1}catch(e){return 0}})()')
    _pre = c.ev('(function(){try{return String((window.__l2ActionListTrace||[]).length)}'
                'catch(e){return "-1"}})()')
    print('  哨兵写入后长度:', _pre)
    rr = c.ev('(function(){try{'
              'return JSON.stringify({ret:window.__l2FireTrigger("NoSuchDrawXYZ",0)});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,40)})}})()')
    print('  触发不存在区:', rr)
    time.sleep(0.5)
    _post = c.ev('(function(){try{'
                 'var v=window.__l2ActionListTrace||[];'
                 'var hasSent=v.some(function(x){return Array.isArray(x)&&x[0]==="__SENTINEL__"});'
                 'return JSON.stringify({n:v.length,hasSent:hasSent});'
                 '}catch(e){return JSON.stringify({err:"x"})}})()')
    print('  之后:', _post)
    pj = {}
    try:
        pj = json.loads(_post or '{}')
    except Exception:
        pass
    chk('④ 阴性：不存在的区不新增 trace（哨兵仍在且长度未增）',
        pj.get('hasSent') is True and pj.get('n') == int(_pre or 0),
        'hasSent=%r n=%r pre=%r' % (pj.get('hasSent'), pj.get('n'), _pre))
finally:
    c.close()

print()
print('=' * 64)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 64)
sys.exit(0 if fail == 0 else 1)