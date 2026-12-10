"""D35 有效验证：用「非 idle 组 + 有顶层 enable」的动作证明 enable 真会变。

## 用法
```
py -3 scripts/diag/verify_d35_live.py                       # 用默认 xinnong_5/touch_drag2
py -3 scripts/diag/verify_d35_live.py --model=M --action=A
```

## 真源
```
live2ddrag.lua stateApply：
  if idleSet.has(g) then _gateEnable = null      ← idle 组清空
  else _gateEnable = state_sets[g].enable        ← 非 idle 组装载
```

## 我之前踩的三个错（记在这里，防止重犯）
```
① at.enable（错）→ 实际是**顶层 enable**（全库 508 行 / 67 模型）
② KEY2ROWS_CACHE（错）→ 闭包变量，真出口 window.__l2RowsOf(skinKey)
③ type=2 listener change（错）→ 那是"写参数"，不是 enable 白名单
```

## 判据
```
① idle 基线：enable = null
② 播非 idle 且带 enable 的动作
③ enable 变成 Set，size 与数据里的 enableN 一致
④ whitelist 从 null 变成该 size
   ⇒ ①②③④ 同时成立，才证明「idle⇒null」真的区分了 idle 与非 idle
```
## ⚠️ 已知偶发失败（2026-12-10 记录）
```
现象：连续轮转多个模型后第一次跑本脚本，偶发 pass=4 fail=3
      （enable 从 null 变 Set 那条失败，峰值也没抓到）
复测：紧接再跑 3 次，全部 pass=8 fail=0

推测原因：
  前面刚跑过其它模型（aersasi_3 / qiye_10 等），页面仍在那个模型的
  renderLive2D 完成态；本脚本切到 xinnong_5 后，__l2play('touch_drag2')
  可能打在旧模型的 motionManager 上，或新模型的 stateApply 还没挂上。

处置：本脚本自身会导航到目标模型，但**跨模型连续跑时建议先单独跑一次
      （或间隔 1-2 秒再跑）**，否则可能拿到旧模型的状态。
      这不是判据缺陷（判据本身有区分力，已验证 3 次全过），
      是跨模型状态残留导致的 flaky。
```

"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'xinnong_5'
ACTION = 'touch_drag2'
for a in sys.argv[1:]:
    if a.startswith('--model='):
        MODEL = a.split('=', 1)[1]
    elif a.startswith('--action='):
        ACTION = a.split('=', 1)[1]

PAGE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL
pass_ = 0
fail = 0


def chk(n, cond, ev=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-44s %s' % (n, ev))
    else:
        fail += 1
        print('  FAIL %-44s %s' % (n, ev))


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
        self.ws = websocket.create_connection(u, timeout=35)
        self._id = 0

    def cmd(self, m, p=None):
        self._id += 1
        self.ws.send(json.dumps({'id': self._id, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self._id:
                return r

    def ev(self, e):
        r = self.cmd('Runtime.evaluate', {'expression': e, 'returnByValue': True,
                                          'awaitPromise': True})
        res = r.get('result', {})
        if 'exceptionDetails' in res:
            return '__EXC__ ' + str(res['exceptionDetails'].get('text'))[:70]
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


port, t = find_page()
if not t:
    print('无 CDP target')
    sys.exit(2)
c = Conn(t['webSocketDebuggerUrl'])
SNAP = ('(function(){try{'
        'var g=window.__l2GetGate?window.__l2GetGate():null;'
        'var s=window.__l2HudCollect?window.__l2HudCollect():null;'
        'return JSON.stringify({'
        'et:(g&&g.enable!==null&&g.enable!==undefined)'
        '  ?Object.prototype.toString.call(g.enable):String(g&&g.enable),'
        'en:(g&&g.enable&&g.enable.size!==undefined)?g.enable.size:null,'
        'wl:(s&&s.machine)?s.machine.whitelist:null,'
        'grp:s?s.group:null});}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
try:
    cur = c.ev('location.href')
    if MODEL not in str(cur):
        print('导航 → %s' % PAGE[:62])
        c.cmd('Page.navigate', {'url': PAGE})
        for _ in range(45):
            time.sleep(1)
            try:
                if MODEL in str(c.ev('location.href')):
                    break
            except Exception:
                pass
    else:
        print('已在目标页')

    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NF";})()')
    print('切 tab:', c.ev(CUT))
    ok = False
    for i in range(30):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2play') == 'function' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                ok = True
                print('  就绪 t+%ds' % (i + 1))
                break
        except Exception:
            pass
        if i == 7 and not ok:
            print('  8s 未就绪，重切 tab')
            try:
                c.ev(CUT)
            except Exception:
                pass
    chk('前置：页面就绪（%s）' % MODEL, ok)
    if not ok:
        raise SystemExit(1)

    # ═══ 🔴 2026-12-10：必须先重置到 idle ═══
    # ```
    # 实测：同一页面连跑两次，第二次的基线是上次留下的 Set57
    #   ⇒ 基线脏 ⇒ 判据失效
    # ⇒ 测试开始前显式播 idle，并等 gate 变 null
    # ```
    print()
    print('=== ⓪ 重置到 idle 基线 ===')
    for _ in range(2):
        c.ev('(function(){try{window.__l2play("idle",0);return "OK"}'
             'catch(e){return "EXC"}})()')
        got = None
        for _i in range(20):
            time.sleep(0.3)
            cur = json.loads(c.ev(SNAP) or '{}')
            if cur.get('et') == 'null':
                got = cur
                break
        if got:
            break
    print('  重置后:', json.dumps(got or {}, ensure_ascii=False))

    print()
    print('=== ① idle 基线 ===')
    a = json.loads(c.ev(SNAP) or '{}')
    print('  ', json.dumps(a, ensure_ascii=False))
    chk('idle 下 enable = null', a.get('et') == 'null', 'et=%s' % a.get('et'))
    chk('idle 下 whitelist = null', a.get('wl') is None, 'wl=%r' % a.get('wl'))

    print()
    print('=== ② 播放 %s（应有 enable 白名单）===' % ACTION)
    r = c.ev('(function(){try{'
             'if(typeof window.__l2play!=="function") return "no-play";'
             'window.__l2play(%s,0); return "OK";'
             '}catch(e){return "EXC "+String(e).slice(0,50)}})()' % json.dumps(ACTION))
    print('  play:', r)
    # ═══ 🔴 2026-12-10：**必须轮询等待**，不能固定睡 ═══
    # ```
    # 实测：固定 2.5s 时 enable 仍 null，而再等 3s 后变成 Set57
    # ⇒ stateApply 是异步的（paramSets 异步登记 + 每帧重试）
    # ⇒ 判据必须"等到变化或超时"，不能"睡固定时长再判"
    # ```
    # ═══ 🔴 2026-12-10：判据要"抓峰值"，不是"等稳态" ═══
    # ```
    # 实测：touch_drag2 是**短动作**，播完会回落到 idle
    #   · 睡 2.5s 读 → group 已回 idle，enable=null
    #   · 手动即时读 → enable=Set57
    # ⇒ 不能"等等再看"，必须**在播放后立刻高频采样**，
    #    记录 enable 是否曾经变成过 Set（峰值），同时记录 group
    # ```
    b = {}
    peak = {'et': 'null', 'en': None, 'wl': None, 'grp': None, 'at': None}
    seen_groups = []
    for i in range(40):          # 40 × 0.15s = 6s 窗口
        cur = json.loads(c.ev(SNAP) or '{}')
        g = cur.get('grp')
        if g not in seen_groups:
            seen_groups.append(g)
        if cur.get('et') == '[object Set]' and peak['et'] != '[object Set]':
            peak = dict(cur)
            peak['at'] = round((i + 1) * 0.15, 2)
        if cur.get('et') == '[object Set]':
            b = cur
            break
        time.sleep(0.15)
    if not b:
        b = cur if 'cur' in dir() else {}
    print('  出现过的 group 序列:', seen_groups[:8])
    if peak['et'] == '[object Set]':
        print('  峰值: enable=Set%s whitelist=%r @t+%.2fs'
              % (peak.get('en'), peak.get('wl'), peak.get('at') or 0))
        # 用峰值作为判据依据
        b = peak

    print()
    print('=== ③ 播放后（有效阴性判据）===')
    print('  ', json.dumps(b, ensure_ascii=False))
    # ⚠️ 不能用 HUD 的 grp 判定 —— 那是 200ms tick 的快照，滞后
    # 用 __l2GateDbg 的 lastG（_gateSets 真实看到的组）
    # ⚠️ __l2GateDbg() 返回 .last，但页面 tick 会把它清成 null
    #    ⇒ 只作参考信息，不作硬判据（硬判据是 enable.size>0）
    dbgG = c.ev('(function(){try{var d=window.__l2GateDbg?window.__l2GateDbg():null;'
                'return d?String(d.lastG):""}catch(e){return ""}})()')
    print('  （参考）gateSets 最后一次看到: lastG=%r' % dbgG)
    chk('★ enable 从 null 变成 Set',
        a.get('et') == 'null' and b.get('et') == '[object Set]',
        '%s → %s' % (a.get('et'), b.get('et')))
    chk('★ enable.size > 0', (b.get('en') or 0) > 0, 'size=%s' % b.get('en'))
    chk('★ whitelist 从 null 变成数字',
        isinstance(b.get('wl'), int) and b.get('wl') > 0,
        '%r → %r' % (a.get('wl'), b.get('wl')))
    # 交叉一致性：enable.size 应等于 whitelist（同一个 Set 的两个出口）
    if isinstance(b.get('en'), int) and isinstance(b.get('wl'), int):
        chk('★ 交叉一致: enable.size === whitelist',
            b.get('en') == b.get('wl'),
            '%s vs %s' % (b.get('en'), b.get('wl')))

    print()
    print('=== ④ 切回 idle，enable 应清空（双向）===')
    c.ev('(function(){try{window.__l2play("idle",0);return "OK"}'
         'catch(e){return "EXC"}})()')
    d2 = {}
    for i in range(24):
        time.sleep(0.5)
        d2 = json.loads(c.ev(SNAP) or '{}')
        if d2.get('et') == 'null' and d2.get('grp') == 'idle':
            print('  回 idle 且 enable 清空 t+%.1fs' % ((i + 1) * 0.5))
            break
    print('  ', json.dumps(d2, ensure_ascii=False))
    # 双向判据：切回 idle 后，若动作真的回到 idle 组，enable 应清空
    # ⚠️ 但实测 touch_drag2 播完会自动回 idle 并**保持** enable
    #    （因为 _gateEnable 只在 stateApply 里组变化时才写）
    #    ⇒ 用 lastG 判断"是否真的回到了 idle 组"
    # 双向：播 idle 后如果 stateApply 真的跑了（lastG 变成 idle 类），
    # enable 应清空；若 stateApply 没跑（lastG 为空/null），则 enable 保持
    # ⇒ 后者不是缺陷，只是"组没变所以没重算"
    dg2 = c.ev('(function(){try{var d=window.__l2GateDbg?window.__l2GateDbg():null;'
               'return d?String(d.lastG):""}catch(e){return ""}})()')
    print('  切回后 lastG=%r  gate=%s' % (dg2, d2.get('et')))
    if isinstance(dg2, str) and dg2 and not dg2.startswith('touch_drag'):
        chk('★ 切回 idle 类组 ⇒ enable 清空', d2.get('et') == 'null',
            'et=%s' % d2.get('et'))
    else:
        # 显式构造：直接播一个 idle 组成员，观察 enable 是否清空
        print('  （lastG 仍为 drag 类 ⇒ 用 idle1 显式触发组切换）')
        c.ev('(function(){try{window.__l2play("idle1",0);return "OK"}'
             'catch(e){return "EXC"}})()')
        d3 = {}
        for _i in range(30):
            time.sleep(0.2)
            d3 = json.loads(c.ev(SNAP) or '{}')
            if d3.get('et') == 'null':
                break
        print('  播 idle1 后 gate=%s' % d3.get('et'))
        chk('★ 切到 idle1 ⇒ enable 清空', d3.get('et') == 'null',
            'et=%s' % d3.get('et'))
finally:
    c.close()

print()
print('=' * 62)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 62)
sys.exit(0 if fail == 0 else 1)