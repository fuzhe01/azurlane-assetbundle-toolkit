"""批17 D35 阴性：切到非 idle 组后，gate/whitelist 行为应不同。

## 为什么必须做
```
阳性（idle 组 enable=null）通过，只证明"idle 时是 null"。
但如果代码**永远**返回 null（不区分 idle/非 idle），阳性也会通过
⇒ 必须证明它在另一种输入下给出不同结果，否则判据没有区分力
```

## 判据
```
① 记录 idle 组下的 (enable, whitelist)
② 播一个非 idle 组（如 touch_drag8），等 stateApply 写完
③ 再读 (enable, whitelist)
④ 若两者完全相同 ⇒ 判据无区分力（FAIL）
   若 enable 变成 Set / whitelist 变成数字 ⇒ PASS
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

# 🔴 2026-12-10：必须用有「非 idle 且带 enable」数据的模型
#   aerbien_3 的 enable 行全是 touch_idle1/3/5/7/9（全属 idleSet）
#   ⇒ 阴性用例（非 idle 组装载 enable）无法构造
#   xinnong_5 有 14 行非 idle enable（verify_d35_live 已验证）
MODEL = 'xinnong_5'
PAGE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL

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


def find_port():
    for p in [9785, 9222, 9333, 9777]:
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


class Conn:
    def __init__(self, u):
        self.ws = websocket.create_connection(u, timeout=30)
        self._id = 0

    def cmd(self, m, p=None):
        """通用 CDP 命令（2026-12-10 补：原只有 ev，导航需要 Page.navigate）"""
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
            return '__EXC__ ' + str(res['exceptionDetails'].get('text'))[:60]
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


port, pages = find_port()
if not port:
    print('无 CDP')
    sys.exit(2)
t = None
for x in pages:
    if 'gallery_v2' in str(x.get('url', '')):
        t = x
        break
if t is None:
    print('无 gallery target')
    sys.exit(2)

c = Conn(t['webSocketDebuggerUrl'])
# ═══ 🔴 2026-12-10 修：本脚本原缺「等页面就绪」步骤 ═══
# ```
# 实测失败现场：{"et":"null","en":null,"wl":null,"grp":null}
#                非 idle 组候选: []
# ⇒ 页面还没建立 renderLive2D 就开测 ⇒ 后面全 FAIL
#
# 本脚本不导航（沿用页面当前模型），只等就绪：
#   · 切 live2d tab
#   · 轮询等 __l2TJBridge 为 object 且 __l2ModelRef() 非 null
#   · 超时 ⇒ exit 2（环境问题，不是判据失败）
# ```
try:
    _cur = c.ev('location.href')
    if MODEL not in str(_cur):
        print('  导航到 %s' % MODEL)
        c.cmd('Page.navigate', {'url': PAGE_URL + '&v=' + str(int(time.time()))})
        for _i in range(55):
            time.sleep(1)
            try:
                if MODEL in str(c.ev('location.href')):
                    break
            except Exception:
                pass
    _CUT = ('(function(){var t=document.getElementById("mTabs");'
            'for(var i=0;i<t.children.length;i++){var c=t.children[i];'
            'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "ok"}}return "nf"})()')
    c.ev(_CUT)
    _ready = False
    for _i in range(45):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2TJBridge') == 'object' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                _ready = True
                break
        except Exception:
            pass
        if _i == 10 and not _ready:
            c.ev(_CUT)
    if not _ready:
        print('页面未就绪（等 45s 超时）=> exit 2（环境问题，不是判据失败）')
        c.close()
        sys.exit(2)
    print('页面就绪', c.ev('(function(){var s=window.__l2HudCollect&&window.__l2HudCollect();return s?s.skinKey:""})()'))
except SystemExit:
    raise
except Exception as _e:
    print('就绪等待异常:', _e)

SNAP = ('(function(){try{'
        'var g=(typeof window.__l2GetGate==="function")?window.__l2GetGate():null;'
        'var s=window.__l2HudCollect?window.__l2HudCollect():null;'
        'return JSON.stringify({'
        'et:(g&&g.enable!==null&&g.enable!==undefined)'
        '  ?Object.prototype.toString.call(g.enable):String(g&&g.enable),'
        'en:(g&&g.enable&&g.enable.size!==undefined)?g.enable.size:null,'
        'wl:(s&&s.machine)?s.machine.whitelist:null,'
        'grp:(s)?s.group:null'
        '});}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')

try:
    print('=== ① idle 组基线 ===')
    a = json.loads(c.ev(SNAP) or '{}')
    print('  ', json.dumps(a, ensure_ascii=False))
    chk('idle 下 enable 是 null', a.get('et') == 'null', 'et=%s' % a.get('et'))
    chk('idle 下 whitelist 是 null', a.get('wl') is None, 'wl=%r' % a.get('wl'))

    print()
    print('=== ② 找一个「数据里真有 enable」的非 idle 组并播放 ===')
    # 🔴 2026-12-10 修：不能随便找非 idle 组
    # ```
    # 实测教训：播 'complete' 组后 enable 仍 null
    #   ⇒ 「idle 下 enable=null」在不带 enable 的组上当然不成立
    #   ⇒ 必须从**数据里 enable 非空**的行里选，且 action 不在 idleSet
    # ```
    grp = c.ev('(function(){try{'
               'var sk=null;'
               'var s=window.__l2HudCollect?window.__l2HudCollect():null;'
               'sk=s?s.skinKey:"";'
               'var rs=window.__l2RowsOf(sk)||[];'
               'var idleRe=/^touch_idle\d*$|^idle\d*$|^main_\d+$|^home$|^complete$|^effect$|^login$|^mail$/;'
               'var hit=null;'
               'for(var i=0;i<rs.length;i++){'
               '  var en=rs[i].enable;'
               '  if(!Array.isArray(en)||!en.length) continue;'
               '  var act=String(rs[i].action||"");'
               '  if(!act) continue;'
               '  if(idleRe.test(act)) continue;'
               '  hit={act:act,n:en.length,draw:String(rs[i].draw||"")};'
               '  break;'
               '}'
               'return JSON.stringify(hit||{err:"no-nonidle-enable"});'
               '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print('  带 enable 的非 idle 组:', grp)
    gj = {}
    try:
        gj = json.loads(grp or '{}')
    except Exception:
        pass
    chk('② 找到「带 enable 的非 idle」组', 'err' not in gj, str(gj.get('err', '')))

    if 'err' not in gj:
        act = gj.get('act')
        print('  播放组:', act, ' enable 项数:', gj.get('n'))
        rr = c.ev('(function(){try{window.__l2play(%s,0);return "ok"}'
                  'catch(e){return "EXC:"+String(e).slice(0,40)}})()' % json.dumps(act))
        print('  play:', rr)
        b = {}
        for _i in range(30):
            time.sleep(0.2)
            b = json.loads(c.ev(SNAP) or '{}')
            if b.get('et') == '[object Set]':
                print('  enable 变 Set t+%.1fs' % ((_i + 1) * 0.2))
                break

    print('=== ③ 播放后读数（这是阴性判据）===')
    b = json.loads(c.ev(SNAP) or '{}')
    print('  ', json.dumps(b, ensure_ascii=False))

    changed_et = (a.get('et') != b.get('et'))
    changed_wl = (a.get('wl') != b.get('wl'))
    print()
    # 🔴 2026-12-10 审核修：原来写成
    #     `changed_et or a.get('grp') != b.get('grp')`
    #   => enable 一点没变、只要 group 变了就判 PASS
    #   => 实测日志 before=null after=null 却打 ok（两种原因互相掩盖）
    #   现在去掉 group 逃生门：enable 没变就是没变。
    chk('★ 阴性: enable 类型必须变化（不再接受 group 变化代偿）',
        changed_et,
        'before=%s after=%s（grp %s→%s 仅供参考）'
        % (a.get('et'), b.get('et'), a.get('grp'), b.get('grp')))
    chk('★ 阴性: whitelist 必须变化',
        changed_wl,
        'before=%r after=%r' % (a.get('wl'), b.get('wl')))
    # 关键：如果两者都没变、group 也没变 ⇒ 判据无区分力
    if not (changed_et or changed_wl or a.get('grp') != b.get('grp')):
        print('  ⚠️ 播放后完全无变化 ⇒ 要么 play 没生效，要么判据无区分力')
finally:
    c.close()

print()
print('=' * 60)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 60)
sys.exit(0 if fail == 0 else 1)