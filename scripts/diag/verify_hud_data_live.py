"""验证 HUD 数据层在真页面里能产出真实数据（批 14-1 DoD 6.5）。

## 判据（读载荷，不读状态标签）
```
① __l2HudCollect 存在且可调用
② 产出对象的 12 个键都在（即使某些组为空）
③ machine 组有真实值：idle 变体号非 null、machines 非空
④ tap 组能读到判定区（count > 0）
⑤ view 组的时源走 __l2Now
⑥ 阴性：__l2ClockOverride 钉住时间后，t 必须跟随
```
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

READY = ('(function(){return typeof window.__l2play==="function" '
         '&& !!(window.__l2ModelRef&&window.__l2ModelRef())})()')

PROBE = r"""(function(){
  var out = {};
  try{
    out.hasCollect = typeof window.__l2HudCollect === 'function';
    out.hasMaker = typeof window.L2DHudData === 'object';
    if(!out.hasCollect){
      // 尝试主动 install
      if(window.L2DHudData && typeof window.L2DHudData.install === 'function'){
        window.L2DHudData.install();
        out.hasCollect = typeof window.__l2HudCollect === 'function';
        out.autoInstalled = true;
      }
    }
    if(!out.hasCollect) return JSON.stringify(out);

    var snap = window.__l2HudCollect();
    out.keys = Object.keys(snap).sort();
    out.skinKey = snap.skinKey;
    out.group = snap.group;
    out.t = snap.t;

    // machine 组
    out.machine = {
      idle: snap.machine.idle,
      hasMachines: Array.isArray(snap.machine.machines),
      machinesCount: (snap.machine.machines||[]).length,
      sample: (snap.machine.machines||[]).slice(0,3),
      gatesCount: (snap.machine.gates||[]).length,
      whitelist: snap.machine.whitelist,
    };
    // motion 组
    out.motion = {
      name: snap.motion.name,
      clipsCount: (snap.motion.clips||[]).length,
      sampleClip: (snap.motion.clips||[])[0],
      fallback: snap.motion.fallback,
    };
    // state 组
    out.state = {
      total: snap.state.total,
      litCount: snap.state.litCount,
      sample: (snap.state.lit||[]).slice(0,3),
    };
    // diff 组
    out.diff = {
      count: snap.diff.count,
      sample: (snap.diff.rows||[]).slice(0,3),
    };
    // tap 组
    out.tap = {
      count: snap.tap.count,
      sample: (snap.tap.areas||[]).slice(0,3),
      onScreenCount: (snap.tap.areas||[]).filter(function(a){return a.onScreen}).length,
    };
    // view 组
    out.view = snap.view;
    // 补出口检查
    out.exits = {
      l2Now: typeof window.__l2Now === 'function',
      l2SkinKey: typeof window.__l2SkinKey === 'function',
      l2IdleNumOf: typeof window.__l2IdleNumOf === 'function',
      l2UserView: !!window.__l2UserView,
      l2IdleFallback: window.__l2IdleFallback !== undefined,
    };
  }catch(e){ out.err = String(e) + '@' + (e.stack||'').split('\n')[1]; }
  return JSON.stringify(out);
})"""

# 时源测试：钉住时间
TIME_TEST = r"""(function(){
  var out = {};
  try{
    var before = window.__l2HudCollect().t;
    // 钉住到 100 秒
    window.__l2ClockOverride = { seconds: 100 };
    var after = window.__l2HudCollect().t;
    window.__l2ClockOverride = { seconds: 200 };
    var after2 = window.__l2HudCollect().t;
    delete window.__l2ClockOverride;
    out.before = before;
    out.pinned100 = after;
    out.pinned200 = after2;
    out.pinWorks = (Math.abs(after - 100) < 0.01 && Math.abs(after2 - 200) < 0.01);
  }catch(e){ out.err = String(e).slice(0,150); }
  return JSON.stringify(out);
})"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3',
                          win=(1400, 900), tag='hud1')
try:
    time.sleep(22)
    print('切 tab:', pg.ev(CUT))
    ok = False
    for _ in range(40):
        try:
            if pg.ev(READY) is True:
                ok = True
                break
        except Exception:
            pass
        time.sleep(0.75)
    if not ok:
        print('❌ 页面未就绪')
        raise SystemExit(1)

    print('\n=== ① HUD 数据层读数 ===')
    r = pg.ev(PROBE)
    print(r)
    d = json.loads(r) if r else {}

    print('\n=== ② 时源（S11 钉住测试）===')
    r2 = pg.ev(TIME_TEST)
    print(r2)
    d2 = json.loads(r2) if r2 else {}

    print('\n' + '=' * 70)
    print('判据结果')
    print('=' * 70)
    checks = []

    checks.append(('__l2HudCollect 存在', d.get('hasCollect') is True))
    checks.append(('L2DHudData 已加载', d.get('hasMaker') is True))

    keys = d.get('keys') or []
    need = ['machine', 'motion', 'state', 'diff', 'tap', 'view',
            'zones', 'carried', 'rings', 'dots', 'palette', 'override', 'play']
    missing = [k for k in need if k not in keys]
    checks.append(('12 组键齐全', len(missing) == 0))

    m = d.get('machine') or {}
    # idle 变体号：idle 组 → 1，不是 null
    checks.append(('machine.idle 非 null', m.get('idle') is not None))
    checks.append(('machine.machines 非空', (m.get('machinesCount') or 0) > 0))

    mp = d.get('motion') or {}
    checks.append(('motion.clips 非空', (mp.get('clipsCount') or 0) > 0))

    st = d.get('state') or {}
    checks.append(('state.total > 0', (st.get('total') or 0) > 0))
    checks.append(('state.litCount > 0', (st.get('litCount') or 0) > 0))

    tp = d.get('tap') or {}
    checks.append(('tap.count > 0', (tp.get('count') or 0) > 0))

    ex = d.get('exports') or {}
    checks.append(('__l2Now 存在', ex.get('l2Now') is True))
    checks.append(('__l2SkinKey 存在', ex.get('l2SkinKey') is True))
    checks.append(('__l2UserView 存在', ex.get('l2UserView') is True))

    checks.append(('阴性: 钉住时间生效', d2.get('pinWorks') is True))

    allok = True
    for name, ok_ in checks:
        allok = allok and ok_
        print('  %-30s %s' % (name, '✅' if ok_ else '❌'))

    print()
    print('  明细:')
    print('    skinKey = %r' % d.get('skinKey'))
    print('    group   = %r' % d.get('group'))
    print('    idle    = %r' % m.get('idle'))
    print('    machines= %d 个，样例 %s' % (m.get('machinesCount') or 0,
                                          json.dumps((m.get('sample') or [])[:2])))
    print('    gates   = %d 个' % (m.get('gatesCount') or 0))
    print('    clips   = %d 个' % (mp.get('clipsCount') or 0))
    print('    state   = %d/%d 亮' % (st.get('litCount') or 0, st.get('total') or 0))
    print('    diff    = %d 条' % (d.get('diff', {}).get('count') or 0))
    print('    tap     = %d 个区（%d 在画布内）'
          % (tp.get('count') or 0, tp.get('onScreenCount') or 0))
    print('    view    = %s' % json.dumps(d.get('view')))
    if missing:
        print('    缺键: %s' % missing)
    if d.get('err'):
        print('    err: %s' % d['err'])

    print()
    print('总判定: %s' % ('PASS' if allok else 'FAIL'))
    if not allok:
        raise SystemExit(1)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass