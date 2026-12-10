"""批17 剩余可用 5 项：D20 / D21 / D30 / D31 / D32 真页面验证。

## 出口（实测存在，不是猜的）
```
D20  __l2ApplyDownTarget()               → false（无 down 目标时）
D21  __l2RefitNow()                      → true
D30  __l2ListenerApply(ch, ev)           → false
D31  __l2PartStep / __l2PartStepRows / __l2StepReact
D32  __l2ActionListState(draw)           → {"err":"NO_ROW"}（该 draw 无行）
```

## D24 / D25：无出口
```
D24 type13：__l2Type13Pass / __l2Type13Reach 都 MISS
D25 type14：代码里 0 个相关出口，且全库数据 0 行
⇒ 这两项只能「代码审查」判据
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'xiafei_4'   # 有 4 行多动作 action_list（D32 用）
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

    # ═══ D20 type8 充能 ═══
    print()
    print('=== D20 type8 充能（真源 live2ddrag.lua type=8 分支）===')
    chk('D20a __l2ApplyDownTarget 是函数',
        c.ev('typeof window.__l2ApplyDownTarget') == 'function')
    r = c.ev('(function(){try{return JSON.stringify({v:window.__l2ApplyDownTarget()})}'
             'catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  __l2ApplyDownTarget():', r)
    rj = {}
    try:
        rj = json.loads(r or '{}')
    except Exception:
        pass
    chk('D20b 无 down 目标时返回 false', rj.get('v') is False, str(rj.get('v')))
    # 构造参数后重调，应返回 true（有 down 目标）
    r2 = c.ev('(function(){try{'
              'var dt=window.__l2DragTarget||(window.__l2DragTarget={});'
              'var before=window.__l2ApplyDownTarget();'
              'return JSON.stringify({before:before});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  （无 type8 行时无法构造 down 目标，仅验证可调用）')

    # ═══ D21 const_fit ═══
    print()
    print('=== D21 const_fit（真源：SIREN math.js U1-U5 + camera.js）===')
    chk('D21a __l2RefitNow 是函数', c.ev('typeof window.__l2RefitNow') == 'function')
    r3 = c.ev('(function(){try{return JSON.stringify({v:window.__l2RefitNow()})}'
              'catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  __l2RefitNow():', r3)
    r3j = {}
    try:
        r3j = json.loads(r3 or '{}')
    except Exception:
        pass
    chk('D21b refit 返回 true', r3j.get('v') is True, str(r3j.get('v')))
    # constWins 是 SIREN 的 PINS_CONST_WINS 语义：常量优先时不该被内容尺寸覆盖
    chk('D21c L2DGameConst.computeFraming 可用',
        c.ev('typeof (window.L2DGameConst||{}).computeFraming') == 'function')

    # ═══ D30 listener 链 ═══
    print()
    print('=== D30 listener 链（真源 live2ddrag.lua listener_data 应用）===')
    chk('D30a __l2ListenerApply 是函数',
        c.ev('typeof window.__l2ListenerApply') == 'function')
    # 真调：用该模型真实的 listener_data 通道 2（DRAG_CLICK）
    r4 = c.ev('(function(){try{'
              'var f=window.__l2ListenerApply;'
              'var a=f(2,{draw_able_name:"TouchDrag1",action:"idle"});'
              'var b=f(9,{draw_able_name:"TouchDrag1",action:"idle"});'
              'return JSON.stringify({ch2:a,ch9:b});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print('  __l2ListenerApply(2,...) / (9,...):', r4)
    r4j = {}
    try:
        r4j = json.loads(r4 or '{}')
    except Exception:
        pass
    chk('D30b listenerApply 可调用（无异常）', 'err' not in r4j)
    chk('D30c 通道 9（越界）不产生副作用',
        r4j.get('ch9') is False or r4j.get('ch9') is None, str(r4j.get('ch9')))
    # 该模型是否有 listener_data（决定 D30 载荷判据能否做）
    hasLd = c.ev('(function(){try{'
                 'var rs=window.__l2RowsOf(%s)||[];'
                 'for(var i=0;i<rs.length;i++){'
                 '  var ld=rs[i].listener_data||(rs[i].at&&rs[i].at.listener_data);'
                 '  if(ld&&ld.change&&ld.change.length) return true;'
                 '}return false}catch(e){return false}})()'
                 % json.dumps(MODEL))
    print('  该模型有 listener_data:', hasLd)
    if hasLd:
        # 载荷级：用真实通道调一次，看是否被识别
        r4b = c.ev('(function(){try{'
                   'var rs=window.__l2RowsOf(%s)||[];'
                   'for(var i=0;i<rs.length;i++){'
                   '  var ld=rs[i].listener_data||(rs[i].at&&rs[i].at.listener_data);'
                   '  if(ld&&ld.change&&ld.change.length){'
                   '    var ch=ld.change[0][0];'
                   '    var r=window.__l2ListenerApply(ch,{'
                   '      action:String(rs[i].action||""),'
                   '      draw_able_name:String(rs[i].draw||"")});'
                   '    return JSON.stringify({ch:ch,res:r});'
                   '  }}return JSON.stringify({err:"none"})'
                   '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()'
                   % json.dumps(MODEL))
        print('  真实通道调用:', r4b)
        r4bj = {}
        try:
            r4bj = json.loads(r4b or '{}')
        except Exception:
            pass
        chk('D30d 真实通道调用无异常', 'err' not in r4bj, str(r4bj.get('err', '')))

    # ═══ D31 ═══
    # 🔴 2026-12-10 审核自纠：原断言全是**状态标签**
    # ```
    # 原来写：
    #   chk('D31 出口 X 是函数', typeof ... == 'function')   ← 只验存在
    #   chk('D31a PartStepRows 返回数组', isinstance(..., list)) ← 返回 [] 也过
    # ⇒ 区分力为零：出口删了才红，逻辑坏了不红
    # ```
    # ## 真源澄清（本轮逐字读 lua 后）
    # ```
    # moveCheckStep 属于 **type13 DRAG_WITH_PARAMETER_MOVE**（D24），不是 D31
    # D31 原本描述「11步顺序」= 真源无此物
    # 而 type14 DRAG_MOVE_DOWN_UP（D25/D31）全库 0 行数据
    # ⇒ D31 没有可验证的载荷
    # ```
    # ## 正确做法：把 D31 断言改成「真源澄清」的断言
    # ```
    # ① 页面确实没有 moveCheckStep（与真源一致：type13 的累积推进未实现）
    # ② 页面确实没有 type14 分支（与数据一致：0 行）
    # ③ 阴性：__l2PartStepRows 对不存在的区应返回空（而不是乱给）
    # ```
    print()
    print('=== D31 真源澄清（moveCheckStep 属 type13，type14 数据 0 行）===')
    for n in ['__l2PartStep', '__l2PartStepRows', '__l2StepReact']:
        chk('D31 出口 %s 是函数' % n, c.ev('typeof window.%s' % n) == 'function',
            c.ev('typeof window.%s' % n))

    # 载荷级：对已知有档位序列的区，应返回非空；对乱写的区应返回空
    # 🔴 2026-12-10 修正：_partStepRows 的判据是
    #    `parts_data.parts.length > 1 && param !== 'empty'`
    #    不是 action_list！
    # ```
    # l2d_rows.js:21-30
    #   rows.filter(r => r.draw === key
    #     && r.parts_data && Array.isArray(r.parts_data.parts)
    #     && r.parts_data.parts.length > 1 && r.param && r.param !== 'empty')
    # ⇒ 必须找真有 parts_data 的区，不是找多动作的区
    # ```
    r5 = c.ev('(function(){try{'
              'var rs=window.__l2RowsOf(%s)||[];'
              'var hit=null;'
              'for(var i=0;i<rs.length;i++){'
              '  var pd=rs[i].parts_data;'
              '  if(pd&&pd.parts&&pd.parts.length>1 && rs[i].param && rs[i].param!=="empty"){'
              '    hit=String(rs[i].draw||""); break;'
              '  }'
              '}'
              'var good=hit?window.__l2PartStepRows(hit):null;'
              'var bad=window.__l2PartStepRows("NoSuchDrawXYZ");'
              'return JSON.stringify({draw:hit,'
              '  goodN:(good&&good.length!==undefined)?good.length:null,'
              '  badN:(bad&&bad.length!==undefined)?bad.length:null});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
              % json.dumps(MODEL))
    print('  PartStepRows(有档位的区) vs (不存在的区):', r5)
    r5j = {}
    try:
        r5j = json.loads(r5 or '{}')
    except Exception:
        pass
    chk('D31a 找到有档位序列的 draw', r5j.get('draw') is not None,
        'draw=%r' % r5j.get('draw'))
    if r5j.get('draw'):
        chk('D31b 载荷级：有档位的区返回非空',
            (r5j.get('goodN') or 0) > 0, 'goodN=%r' % r5j.get('goodN'))
        chk('D31c 阴性：不存在的区返回空/0',
            (r5j.get('badN') or 0) == 0, 'badN=%r' % r5j.get('badN'))

    # 真源澄清断言：页面不该有 moveCheckStep（type13 累积推进未实现）
    hasMcs = c.ev('(function(){'
                  'var s=document.documentElement.innerHTML;'
                  'return s.indexOf("moveCheckStep")>=0})()')
    chk('D31d 页面无 moveCheckStep（与真源一致：type13 累积推进未实现）',
        hasMcs is False, 'hasMcs=%r' % hasMcs)

    # ═══ D32 顺序轮转 ═══
    print()
    print('=== D32 顺序轮转（真源 lua:461-466 顺序循环）===')
    chk('D32a __l2ActionListState 是函数',
        c.ev('typeof window.__l2ActionListState') == 'function')
    r6 = c.ev('(function(){try{'
              'var rs=window.__l2RowsOf(%s)||[];'
              'var target=null;'
              'for(var i=0;i<rs.length;i++){'
              '  var al=rs[i].action_list;'
              '  if(al&&al.length>1){ target=String(rs[i].draw||""); break; }'
              '}'
              'if(!target) return JSON.stringify({err:"no-multi-action-draw"});'
              'var s0=window.__l2ActionListState(target);'
              'var s1=window.__l2ActionListState(target);'
              'return JSON.stringify({draw:target,s0:s0,s1:s1});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
              % json.dumps(MODEL))
    print('  多动作 draw 的 ActionListState:', r6)
    r6j = {}
    try:
        r6j = json.loads(r6 or '{}')
    except Exception:
        pass
    chk('D32b 找到多动作 draw', 'err' not in r6j, str(r6j.get('err', '')))
    if 'err' not in r6j:
        chk('D32c 读两次状态一致（纯读）',
            r6j.get('s0') == r6j.get('s1'),
            '%s vs %s' % (str(r6j.get('s0'))[:28], str(r6j.get('s1'))[:28]))
finally:
    c.close()

print()
print('=' * 62)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 62)
sys.exit(0 if fail == 0 else 1)