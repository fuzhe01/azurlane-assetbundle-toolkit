#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_d35_live_cdp.py — D35 待机门控活体验证（走 cdp_helper 动态端口）。

复用 verify_d35_live.py 的判据，仅把连接方式换成 cdp_helper.open_page：
原脚本连固定端口 9785/9222/9333，而 9333 常被 Nemesis WebView 占用 ⇒
CDP 会连到错误页面。本脚本用 cdp_helper 随机端口 + 内核级进程兜底，互不干扰。

判据（与 verify_d35_live.py 完全一致，读载荷不读标签）：
  ① idle 基线：enable = null、whitelist = null
  ② 播非 idle 且带 enable 的动作（touch_drag2）
  ③ enable 从 null → Set、size>0、whitelist 从 null → 数字、两者相等（抓峰值）
  ④ 显式播 idle1 ⇒ enable 清空
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper  # noqa: E402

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


SNAP = ('(function(){try{'
        'var g=window.__l2GetGate?window.__l2GetGate():null;'
        'var s=window.__l2HudCollect?window.__l2HudCollect():null;'
        'return JSON.stringify({'
        'et:(g&&g.enable!==null&&g.enable!==undefined)'
        '  ?Object.prototype.toString.call(g.enable):String(g&&g.enable),'
        'en:(g&&g.enable&&g.enable.size!==undefined)?g.enable.size:null,'
        'wl:(s&&s.machine)?s.machine.whitelist:null,'
        'grp:s?s.group:null});}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')

# 模仿 probe_para_range_effect.py 的稳健切法：等 mTabs 渲染出**可用**的 live2d tab 再切。
# 薄驱动第一版打开后立刻切 tab（mTabs 尚未渲染）⇒ 返回 NO/NF，__l2play 打在 login stub 上
# ⇒ group 恒 'login'、enable 恒 null ⇒ 假红（4 pass/3 fail），不是 D35 缺陷。
CUT = (r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()""".replace("live2d'&&!c", "live2d'&&!c"))

pg = cdp_helper.open_page(PAGE, win=(1400, 900), tag='d35')
try:
    cut = ''
    for i in range(60):            # 30s：等 skin 列表 + mTabs 渲染出 live2d tab
        time.sleep(0.5)
        try:
            cut = str(pg.ev(CUT)).strip().strip('"')
        except Exception:
            cut = ''
        if cut in ('OK', 'A'):
            break
    print('切 tab: %s (第 %d 次)' % (cut, i + 1))
    ok = False
    for i in range(40):
        time.sleep(1)
        try:
            if pg.ev('typeof window.__l2play') == 'function' and \
               pg.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                ok = True
                print('  就绪 t+%ds' % (i + 1))
                break
        except Exception:
            pass
        if i == 10 and not ok:
            pg.ev(CUT)
    chk('前置：页面就绪（%s）' % MODEL, ok)
    if not ok:
        raise SystemExit(1)

    # 🔴 2026-12-16：login 开场动作在播时，play() 入口的「播放中必须等」门控
    #   会把 __l2play(非FORCE) 拦下（login 不在 idle/main/home 豁免里 ⇒ 被判 non-idle）。
    #   这会让 touch_drag2 从没真正播起来 ⇒ stateApply 不写 _gateEnable ⇒ 假红。
    #   用页面自带消融开关关掉「播放中门控」，让被测动作可达。
    #   ⚠️ 它只影响 play() 入口的播放中拦截，不动 D35 的 enable 白名单判据本身。
    pg.ev('window.__l2PlayingGateOff=1')
    print('已开消融：__l2PlayingGateOff=1（仅放行被测动作，D35 判据不变）')

    print('\n=== ⓪ 重置到 idle 基线 ===')
    got = None
    for _ in range(3):
        pg.ev('(function(){try{window.__l2play("idle",0);return "OK"}'
              'catch(e){return "EXC"}})()')
        for _i in range(20):
            time.sleep(0.3)
            cur = json.loads(pg.ev(SNAP) or '{}')
            if cur.get('et') == 'null':
                got = cur
                break
        if got:
            break
    print('  重置后:', json.dumps(got or {}, ensure_ascii=False))

    print('\n=== ① idle 基线 ===')
    a = json.loads(pg.ev(SNAP) or '{}')
    print('  ', json.dumps(a, ensure_ascii=False))
    chk('idle 下 enable = null', a.get('et') == 'null', 'et=%s' % a.get('et'))
    chk('idle 下 whitelist = null', a.get('wl') is None, 'wl=%r' % a.get('wl'))

    print('\n=== ② 播放 %s（应有 enable 白名单）===' % ACTION)
    r = pg.ev('(function(){try{'
              'if(typeof window.__l2play!=="function") return "no-play";'
              'window.__l2play(%s,0); return "OK";'
              '}catch(e){return "EXC "+String(e).slice(0,50)}})()' % json.dumps(ACTION))
    print('  play:', r)
    b = {}
    peak = {'et': 'null', 'en': None, 'wl': None, 'grp': None, 'at': None}
    seen_groups = []
    cur = {}
    for i in range(40):          # 40 × 0.15s = 6s 窗口
        cur = json.loads(pg.ev(SNAP) or '{}')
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
        b = cur
    print('  出现过的 group 序列:', seen_groups[:8])
    if peak['et'] == '[object Set]':
        print('  峰值: enable=Set%s whitelist=%r @t+%.2fs'
              % (peak.get('en'), peak.get('wl'), peak.get('at') or 0))
        b = peak

    print('\n=== ③ 播放后（有效阴性判据）===')
    print('  ', json.dumps(b, ensure_ascii=False))
    chk('★ enable 从 null 变成 Set',
        a.get('et') == 'null' and b.get('et') == '[object Set]',
        '%s → %s' % (a.get('et'), b.get('et')))
    chk('★ enable.size > 0', (b.get('en') or 0) > 0, 'size=%s' % b.get('en'))
    chk('★ whitelist 从 null 变成数字',
        isinstance(b.get('wl'), int) and b.get('wl') > 0,
        '%r → %r' % (a.get('wl'), b.get('wl')))
    if isinstance(b.get('en'), int) and isinstance(b.get('wl'), int):
        chk('★ 交叉一致: enable.size === whitelist',
            b.get('en') == b.get('wl'),
            '%s vs %s' % (b.get('en'), b.get('wl')))

    print('\n=== ④ 切回 idle，enable 应清空（双向）===')
    pg.ev('(function(){try{window.__l2play("idle1",0);return "OK"}'
          'catch(e){return "EXC"}})()')
    d3 = {}
    for _i in range(30):
        time.sleep(0.2)
        d3 = json.loads(pg.ev(SNAP) or '{}')
        if d3.get('et') == 'null':
            break
    print('  播 idle1 后 gate=%s' % d3.get('et'))
    chk('★ 切到 idle1 ⇒ enable 清空', d3.get('et') == 'null',
        'et=%s' % d3.get('et'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print('\n' + '=' * 62)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 62)
