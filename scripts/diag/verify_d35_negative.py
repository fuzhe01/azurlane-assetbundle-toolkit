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

    def ev(self, e):
        self._id += 1
        self.ws.send(json.dumps({'id': self._id, 'method': 'Runtime.evaluate',
                                 'params': {'expression': e, 'returnByValue': True,
                                            'awaitPromise': True}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self._id:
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
    print('=== ② 找一个非 idle 组并播放 ===')
    grp = c.ev('(function(){try{'
               'var m=window.__l2ModelRef&&window.__l2ModelRef();'
               'var mm=m&&m.internalModel&&m.internalModel.motionManager;'
               'var d=(mm&&mm.definitions)||{};'
               'var ks=Object.keys(d).filter(function(k){return !/^idle/.test(k);});'
               'return JSON.stringify(ks.slice(0,8));'
               '}catch(e){return "[]"}})()')
    print('  非 idle 组候选:', grp)
    cands = []
    try:
        cands = json.loads(grp or '[]')
    except Exception:
        pass
    chk('存在非 idle 组', len(cands) > 0, 'n=%d' % len(cands))

    if cands:
        target = cands[0]
        print('  播放组:', target)
        r = c.ev('(function(){try{'
                 'if(typeof window.__l2play!=="function") return "no-play";'
                 'window.__l2play(%s,0); return "OK";'
                 '}catch(e){return "EXC "+String(e).slice(0,50)}})()' % json.dumps(target))
        print('  play:', r)
        time.sleep(2.0)   # 等 stateApply 写完 + HUD 200ms tick

        print()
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