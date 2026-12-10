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
    # 🔴 2026-12-10 审核修：
    # ```
    # 原实现：__l2ApplyDownTarget()  无参调用 => 恒 false
    #         且 xiafei_4 的 type8 行数 = 0（全库仅 wuzang_3 有 1 行）
    #         => 永远构造不出 down 目标 => 永真命题
    # 现改为：① 无参调用应 false（无目标）
    #         ② 传 falsy 也应 false
    #         ③ 明确标注「本模型无 type8 行，正向用例无法构造」
    # ```
    print()
    print('=== D20 type8 充能（真源 live2ddrag.lua type=8 分支）===')
    chk('D20a __l2ApplyDownTarget 是函数',
        c.ev('typeof window.__l2ApplyDownTarget') == 'function')

    r = c.ev('(function(){try{'
             'var a=window.__l2ApplyDownTarget();'
             'var b=window.__l2ApplyDownTarget(null);'
             'var e=window.__l2ApplyDownTarget(undefined);'
             'return JSON.stringify({noArg:a,nul:b,undef:e});'
             '}catch(err){return JSON.stringify({err:String(err).slice(0,50)})}})()')
    print('  无参 / null / undefined 调用:', r)
    rj = {}
    try:
        rj = json.loads(r or '{}')
    except Exception:
        pass
    chk('D20b 无参调用不抛异常', 'err' not in rj, str(rj.get('err', '')))
    chk('D20c 传入 falsy 均返回 false（无 down 目标）',
        rj.get('noArg') is False and rj.get('nul') is False and rj.get('undef') is False,
        'noArg=%r nul=%r undef=%r' % (rj.get('noArg'), rj.get('nul'), rj.get('undef')))

    # 该模型是否有 type8 行（决定正向用例能否构造）
    t8 = c.ev('(function(){try{'
              'var rs=window.__l2RowsOf(%s)||[];'
              'var n=0;'
              'for(var i=0;i<rs.length;i++){'
              '  if(String((rs[i].at||{}).type)==="8") n++;'
              '}'
              'return n;}catch(e){return -1}})()' % json.dumps(MODEL))
    print('  本模型 type8 行数:', t8)
    if t8 == 0:
        print('  ⚠️ 本模型无 type8 行 => **正向用例（有 down 目标应返回 true）无法构造**')
        print('     全库仅 wuzang_3 有 1 行 type8，如需正向验证须切到该模型')
    else:
        chk('D20d 本模型有 type8 行（正向用例可构造）', t8 > 0, 'n=%r' % t8)

    # ═══ D21 const_fit ═══
    print()
    print('=== D21 const_fit（真源：SIREN math.js U1-U5 + camera.js）===')
    chk('D21a __l2RefitNow 是函数', c.ev('typeof window.__l2RefitNow') == 'function')
    # 🔴 2026-12-10 审核修：__l2RefitNow 的实现是 `()=>{refit(true); return true}`
    #    => 恒返回 true，断言「返回 true」零区分力
    #    改为读载荷：refit 前后读模型的实际 scale/position，断「确实变了或至少一致」
    r3 = c.ev('(function(){try{'
              'var m=window.__l2ModelRef&&window.__l2ModelRef();'
              'if(!m) return JSON.stringify({err:"no-model"});'
              'var before={x:+m.x.toFixed(2),y:+m.y.toFixed(2),s:+m.scale.x.toFixed(4)};'
              'var r=window.__l2RefitNow();'
              'var after={x:+m.x.toFixed(2),y:+m.y.toFixed(2),s:+m.scale.x.toFixed(4)};'
              'return JSON.stringify({r:r,before:before,after:after});'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print('  refit 前后载荷:', r3)
    r3j = {}
    try:
        r3j = json.loads(r3 or '{}')
    except Exception:
        pass
    chk('D21b refit 可调用且模型存在', 'err' not in r3j, str(r3j.get('err', '')))
    if 'err' not in r3j:
        b, a = r3j.get('before') or {}, r3j.get('after') or {}
        # refit 幂等时（布局没变）前后应一致；若有变化也合法。
        # 关键是**能读到载荷**，而不是读一个恒 true 的返回值。
        chk('D21c refit 后模型仍在且 scale 有效',
            isinstance(a.get('s'), (int, float)) and a.get('s') > 0,
            'scale=%r' % a.get('s'))


    # constWins 是 SIREN 的 PINS_CONST_WINS 语义：常量优先时不该被内容尺寸覆盖
    chk('D21d L2DGameConst.computeFraming 可用（L1 的判据在 verify_d27_d33_l1）',
        c.ev('typeof (window.L2DGameConst||{}).computeFraming') == 'function')

    # ═══ D30 listener 链 ═══
    print()
    print('=== D30 listener 链（真源 live2ddrag.lua listener_data 应用）===')
    chk('D30a __l2ListenerApply 是函数',
        c.ev('typeof window.__l2ListenerApply') == 'function')
    # 真调：用该模型真实的 listener_data 通道 2（DRAG_CLICK）
    # 🔴 2026-12-10 审核修：原 D30b/D30c 无区分力
    #   `__l2ListenerApply` 注入为恒 return false 后，两条仍全绿
    #   => D30c「通道 9 无副作用」被「恒 false」直接满足
    #   改为成对判据：必须证明「合法通道会做事」+「非法通道不做事」
    # ⚠️ 本模型（xiafei_4）实测无 listener_data
    #    => 合法通道的正向用例无法构造
    #    => 本段只做防御性断言（越界/缺 ctx）
    #    => 合法通道的正向验证见 verify_d30_listener.py（用 aersasi_3）
    hasLd = c.ev('(function(){try{'
                 'var rs=window.__l2RowsOf(%s)||[];'
                 'for(var i=0;i<rs.length;i++){'
                 '  var ld=rs[i].listener_data||(rs[i].at&&rs[i].at.listener_data);'
                 '  if(ld&&ld.change&&ld.change.length) return true;'
                 '}return false}catch(e){return false}})()' % json.dumps(MODEL))
    print('  本模型有 listener_data:', hasLd)

    r4 = c.ev('(function(){try{'
              'var f=window.__l2ListenerApply;'
              'if(typeof f!=="function") return JSON.stringify({err:"not-fn"});'
              '/* 先找该模型真实的 listener_data 通道与名字 */'
              'var rs=window.__l2RowsOf(%s)||[];'
              'var real=null;'
              'for(var i=0;i<rs.length;i++){'
              '  var ld=rs[i].listener_data||(rs[i].at&&rs[i].at.listener_data);'
              '  if(ld&&ld.change&&ld.change.length){ real={ch:ld.change[0][0],'
              '    name:(ld.change[0][1]||[])[0]||"", row:rs[i]}; break; }'
              '}'
              'var out={realCh:real?real.ch:null, realName:real?real.name:null};'
              '/* ① 合法通道 + 真实名字 */'
              'if(real){'
              '  out.legalCall=f(real.ch,{draw_able_name:String(real.row.draw||""),'
              '    action:String(real.row.action||"")});'
              '}'
              '/* ② 越界通道 */'
              'out.oob=f(9,{draw_able_name:"TouchDrag1",action:"idle"});'
              '/* ③ 缺 ctx */'
              'out.noCtx=f(real?real.ch:2,null);'
              'return JSON.stringify(out);'
              '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()'
              % json.dumps(MODEL))
    print('  listenerApply 四场景:', r4)
    r4j = {}
    try:
        r4j = json.loads(r4 or '{}')
    except Exception:
        pass
    chk('D30b listenerApply 可调用', 'err' not in r4j, str(r4j.get('err', '')))
    if 'err' not in r4j:
        if hasLd:
            chk('D30c 找到真实 listener 通道（正向用例可构造）',
                r4j.get('realCh') is not None,
                'ch=%r name=%r' % (r4j.get('realCh'), r4j.get('realName')))
        else:
            print('  （本模型无 listener_data ⇒ 跳过 D30c 正向用例，'
                  '见 verify_d30_listener.py）')
        chk('D30d 越界通道 9 返回 false', r4j.get('oob') is False,
            'oob=%r' % r4j.get('oob'))
        chk('D30e 缺 ctx 返回 false（防御）', r4j.get('noCtx') is False,
            'noCtx=%r' % r4j.get('noCtx'))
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

    # 🔴 2026-12-10 审核删除原 D31d：
    # ```
    # 原判据：document.documentElement.innerHTML.indexOf('moveCheckStep') >= 0
    # 实测：31 个外部 <script src> 的 textContent 长度合计 = 0 字节
    #   => 该判据看不到任何外部 js，indexOf 恒返回 -1，断言恒 True
    #   反证：只在外部 js 里存在的 MELLOW_FALLBACK_SHIFT_X / SMOOTH_RATE
    #         在 innerHTML 里也全 False，但运行时 True
    # => 删掉。moveCheckStep 是否实现只能靠「读源码」判断，
    #    见 docs/BATCH17_D24_CORRECTION.md（已确认未实现）
    # ```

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
        # 🔴 2026-12-10 审核修：原 D32c 只证「纯读」（读两次一样），
        #    注入恒返回固定值的假实现后仍过 => 不证轮转
        #    真源 lua:461-466 是顺序循环 idx 0→1→...→0
        chk('D32c 读两次状态一致（纯读，弱判据）',
            r6j.get('s0') == r6j.get('s1'),
            str(r6j.get('s0'))[:40]),
        # 载荷级：n 与 acts 必须一致且 n>1
        chk('D32d 载荷：n>1 且 acts 长度 === n',
            (r6j.get('s0') or {}).get('n', 0) > 1
            and isinstance((r6j.get('s0') or {}).get('acts'), list)
            and len((r6j.get('s0') or {}).get('acts') or []) == (r6j.get('s0') or {}).get('n'),
            'n=%r acts=%d' % ((r6j.get('s0') or {}).get('n'),
                                  len((r6j.get('s0') or {}).get('acts') or []))),
finally:
    c.close()

print()
print('=' * 62)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 62)
sys.exit(0 if fail == 0 else 1)