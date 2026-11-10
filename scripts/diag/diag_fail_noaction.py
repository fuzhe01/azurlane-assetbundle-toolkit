#!/usr/bin/env python3
"""S991：B 桶（43 条「点了没播」）的根因诊断 —— **重写版**。

## 为什么整文件重写（不是打补丁）
上一轮在同一个文件上打了 4 次补丁，4 次全失败；v4 那次 `assert` 失败后
同一条复合命令里的 shell `;` 继续把**旧脚本**跑了起来（产物与上一次逐字相同）。
⇒ 补丁式修改在这个文件上已经不可信。整文件重写 + 写后自检。

## 与 verify_d2_realclick 必须**逐字同源**的三处（这正是前四次失败的根因）
```
① nav：`cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')`
   —— v3 只用 location.href + wait_model（只等 core）⇒ 模型还没进入就读状态
② state 字段：`String((s && s.actionName) || '')`
   —— v2 用了 `s.group`（该字段不存在）⇒ 恒空
③ 点击前必须 `play('idle')` 并轮询到真的进入待机组
   —— v1 没做 ⇒ 动作管理器还没状态
```

## 判据（五类互斥，每类都要能被否证）
```
MISSING_GROUP              直接 play(action) 后组名没变  ⇒ 资源侧：该动作播不了
NOT_DISPATCHED             能播；真实点击后组名没变；__l2IgnoreProbe 前后一样
                           ⇒ 派发链没被触发（onDown/onUp/hitAt 之间断了）
DISPATCH_ATTEMPTED_NO_PLAY 能播；点击后组名没变；但 __l2IgnoreProbe 前后不同
                           ⇒ 派发了、但没播（fireTrigger 里被挡或内部失败）
GATED                      能播；点击时点前**不在待机**且 ignore_action=1
DISPATCH_OK                真实点击后组名变了 ⇒ 本来没问题（几何漂移）
UNREACHABLE_NOW            此刻 SCREENOF 拿不到点
```

## 自检（不通过就不许下结论）
```
① 阳性对照：同模型 TouchHead 必须读出 before 以 idle 开头 && after=='touch_head'
   —— 不通过 ⇒ 该模型所有区标 CONTROL_FAILED，**不进任何判定桶**
② 守恒：五类之和 + CONTROL_FAILED == 输入数
```

用法：
  py -3 scripts/diag/diag_fail_noaction.py --auto --limit 6
  py -3 scripts/diag/diag_fail_noaction.py --models aijier_3 --areas TouchIdle,TouchIdle1
"""
import argparse
import json
import os
import sys
import time
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'

# ── 与 verify_d2_realclick.py 逐字同源（改一处必须同步改另一处）──
JS_STATE = r"""(()=>{try{
  const s=window.__l2StateData&&window.__l2StateData();
  return JSON.stringify({group:String((s&&s.actionName)||''),
    pins: (window.__l2PinsOf?window.__l2PinsOf():null)});
}catch(e){return '{}'}})()"""
JS_PLAY = r"""(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}
catch(e){return 'EXC '+e}})()"""
JS_SCREENOF = r"""(()=>{try{
  if(!window.__L2_SCREENOF) return 'NO_EXIT';
  const v=window.__L2_SCREENOF('%s');
  return JSON.stringify(v===null?null:v);}catch(e){return JSON.stringify({err:String(e)})}})()"""
JS_ACTION = r"""(()=>{try{
  if(typeof window.__l2ActionFor!=='function') return JSON.stringify({err:'NO_ACTIONFOR'});
  return JSON.stringify(window.__l2ActionFor('%s')||null);}catch(e){return JSON.stringify({err:String(e)})}})()"""
JS_PROBE = r"""(()=>{try{
  const f=window.__l2IgnoreProbe;
  const g=window.__l2Gate;
  const ft=window.__l2FireTrigger;
  return JSON.stringify({
    probe:(typeof f==='function')?(f('%s')||null):'NO_EXIT',
    gate:(typeof g==='function')?(g('%s')||null):'NO_EXIT',
    hasFireTrigger:(typeof ft==='function'),
    // 审核 P0-2：__l2ErrLog 是**数组**（index.html:13065），记录函数叫 __l2ErrRec
    // 旧写法 `window.__l2ErrLog()` ⇒ 数组真值 ⇒ TypeError ⇒ 整个 JS_PROBE 被 catch
    // ⇒ probe/gate/hasFireTrigger 三个全 null（这就是前几次全 None 的真根因）
    errLog:(Array.isArray(window.__l2ErrLog)?window.__l2ErrLog.slice(-4):null)});
}catch(e){return JSON.stringify({err:String(e)})}})()"""
JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")

IDLE_LIKE = ('idle', 'main', 'home')


def jload(raw, default=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (
            default if default is not None else {})
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


def wait_model(pg, budget=120):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.5)
        try:
            if pg.ev(JS_READY) is True:
                time.sleep(1.2)
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def nav(pg, model):
    """与 verify_d2_realclick 同一条就绪判据（等 window.GALLERY + core 就绪）。"""
    import cdp_wait
    url = BASE + '?ship=' + model
    try:
        pg.cmd('Page.navigate', {'url': url})
    except Exception:  # noqa: BLE001
        pass
    ok, _secs, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
    if not ok:
        return False
    return wait_model(pg, budget=120)


def group_now(pg):
    return jload(pg.ev(JS_STATE), {}).get('group', '')


def to_idle(pg, budget=4.0):
    """回待机并轮询到真的进入待机组（不是只看 play 返回值）。"""
    pg.ev(JS_PLAY % 'idle')
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.3)
        g = group_now(pg)
        if g and (g.startswith('idle') or g in IDLE_LIKE):
            return g
    return group_now(pg)


def click_at(pg, x, y):
    for t in ('mousePressed', 'mouseReleased'):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': t, 'x': x, 'y': y, 'button': 'left',
                'clickCount': 1, 'buttons': 1})
        time.sleep(0.06)


def control(pg, model):
    """阳性对照：同模型 TouchHead 必须能读出 idle → touch_head。"""
    g0 = to_idle(pg)
    so = jload(pg.ev(JS_SCREENOF % 'TouchHead'), {})
    if so == 'NO_EXIT' or not isinstance(so, dict) or so.get('cx') is None:
        return {'model': model, 'area': 'TouchHead', 'control': True,
                'ok': None, 'detail': 'SCREENOF 无点（对照不可建）'}
    click_at(pg, so['cx'], so['cy'])
    time.sleep(1.8)
    g1 = group_now(pg)
    ok = (str(g0).startswith('idle') and g1 == 'touch_head')
    to_idle(pg)
    return {'model': model, 'area': 'TouchHead', 'control': True, 'ok': ok,
            'before': g0, 'after': g1}


def diag_one(pg, model, area):
    out = {'model': model, 'area': area}
    g0 = to_idle(pg)
    out['before'] = g0
    am = jload(pg.ev(JS_ACTION % area), {})
    out['action_for'] = am
    act = (am or {}).get('action') if isinstance(am, dict) else None
    out['action'] = act

    # ── ① 资源侧：直接播该 action ──
    if act:
        pr = pg.ev(JS_PLAY % act)
        time.sleep(1.8)
        g1 = group_now(pg)
        out['direct'] = {'ret': pr, 'after': g1, 'changed': (g1 != g0)}
        to_idle(pg)
    else:
        out['direct'] = {'ret': None, 'after': None, 'changed': None}

    # ── ② 派发侧：真实点击 + 读 __l2IgnoreProbe ──
    p0 = jload(pg.ev(JS_PROBE % (area, area)), {})
    so = jload(pg.ev(JS_SCREENOF % area), {})
    if so == 'NO_EXIT' or not isinstance(so, dict) or so.get('cx') is None:
        out['click'] = {'skip': 'SCREENOF 无点'}
        out['verdict'] = 'UNREACHABLE_NOW'
        return out
    pre = group_now(pg)
    click_at(pg, so['cx'], so['cy'])
    time.sleep(1.8)
    post = group_now(pg)
    p1 = jload(pg.ev(JS_PROBE % (area, area)), {})
    out['click'] = {'at': [so['cx'], so['cy']], 'before': pre, 'after': post,
                    'changed': (pre != post),
                    'probe_before': (p0 or {}).get('probe'),
                    'probe_after': (p1 or {}).get('probe'),
                    'gate_before': (p0 or {}).get('gate'),
                    'gate_after': (p1 or {}).get('gate'),
                    'has_fire_trigger': (p1 or {}).get('hasFireTrigger'),
                    'errlog_tail': ((p1 or {}).get('errLog') or [])[-4:]}
    to_idle(pg)

    # ── ③ 判定链（S993b 按审核 P0-1/P1-3 重写）──
    _ga = (am or {}).get('ignore_action') if isinstance(am, dict) else None
    _gate = (out['click'].get('gate_after') or {}) if isinstance(out['click'], dict) else {}
    if not am:
        # 配置侧：ACTION_MAP 里没有动作 ⇒ 点击本来就不该播（不是派发缺陷）
        out['verdict'] = 'NO_ACTION_CONFIG'
    elif out['direct'].get('changed') is False:
        out['verdict'] = 'MISSING_GROUP'
    elif out['click'].get('changed'):
        out['verdict'] = 'DISPATCH_OK'
    elif isinstance(_gate, dict) and _gate.get('blocked') is True:
        out['verdict'] = 'GATED'
        out['gate_why'] = _gate.get('why')
    elif _ga == 1 and not (str(pre).startswith('idle') or pre in IDLE_LIKE):
        out['verdict'] = 'GATED'
        out['gate_why'] = 'ignore_action 且点前不在待机'
    else:
        # gate 明确 allowed 但没播 ⇒ 派发到达、内部失败（最接近产品缺陷的一类）
        _pb = out['click'].get('probe_before')
        _pa = out['click'].get('probe_after')
        if _pb is None and _pa is None and not (isinstance(_gate, dict) and _gate.get('why')):
            out['verdict'] = 'UNMEASURABLE'   # 探针与 gate 都读不到 ⇒ 不许猜
        else:
            out['verdict'] = 'DISPATCH_ATTEMPTED_NO_PLAY'
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', default='')
    ap.add_argument('--areas', default='')
    ap.add_argument('--auto', action='store_true')
    ap.add_argument('--limit', type=int, default=6)
    ap.add_argument('--out', default='.diag/fail_noaction_final.json')
    a = ap.parse_args()

    pairs = []
    if a.auto:
        d = json.load(open(os.path.join(_ROOT, '.diag', 'fail_buckets.json'),
                          encoding='utf-8'))
        for k in ('B 点了没播（after 是待机组）', 'C 播了别的动作'):
            for x in (d.get('samples') or {}).get(k) or []:
                pairs.append((x[0], x[1]))
        pairs = pairs[:a.limit]
    else:
        ms = [x.strip() for x in a.models.split(',') if x.strip()]
        ars = [x.strip() for x in a.areas.split(',') if x.strip()]
        pairs = [(m, ar) for m in ms for ar in ars]
    if not pairs:
        print('没有待诊断的区')
        return 2

    print('=' * 94)
    print('B 桶根因诊断（S991 重写版）：%d 个区' % len(pairs))
    print('  与 verify 同源：nav=wait_ready(GALLERY) / state=s.actionName / 点击前 play(idle)')
    print('=' * 94)

    import cdp_helper
    os.environ.setdefault('AL_GPU', '1')
    res = []
    pg = cdp_helper.open_page(BASE + '?ship=' + pairs[0][0], win=(1400, 1000), tag='fno2')
    try:
        if not nav(pg, pairs[0][0]):
            print('首个模型未就绪')
            return 2
        cur = None
        _ctrl_ok = {}       # model -> True/False/None
        for m, ar in pairs:
            if m != cur:
                if not nav(pg, m):
                    print('[%s] 未就绪，跳过' % m)
                    for mm, aa in [x for x in pairs if x[0] == m]:
                        res.append({'model': mm, 'area': aa, 'verdict': 'MODEL_NOT_READY'})
                    cur = m
                    continue
                cur = m
                c = control(pg, m)
                res.append(c)
                mark = '✅' if c.get('ok') else ('⊘' if c.get('ok') is None else '❌')
                print('\n[阳性对照] %s/TouchHead  %s  %r → %r'
                      % (m, mark, c.get('before'), c.get('after')))
                _ctrl_ok[m] = c.get('ok')
                if c.get('ok') is not True:
                    print('  ⇒ 对照未通过，本模型所有区标 CONTROL_FAILED（**不进任何判定桶**）')
            if _ctrl_ok.get(m) is not True:
                # 审核 P1-1：这里原来写的是 `if cur != m: continue`（死代码）
                # ⇒ 对照失败后同模型的第 2 个及以后的区照样被判定
                res.append({'model': m, 'area': ar, 'verdict': 'CONTROL_FAILED'})
                print('  %-14s %-14s ⊘ CONTROL_FAILED' % (m, ar))
                continue
            r = diag_one(pg, m, ar)
            res.append(r)
            d = r.get('direct') or {}
            ck = r.get('click') or {}
            print('  %-14s %-14s direct.changed=%-5s click %r→%r  ⇒ **%s**'
                  % (m, ar, d.get('changed'), ck.get('before'), ck.get('after'),
                     r.get('verdict')))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    real = [r for r in res if not r.get('control')]
    c = Counter(r.get('verdict') for r in real)
    print('\n' + '=' * 94)
    print('B 桶归类（%d 个区）' % len(real))
    for k, v in sorted(c.items(), key=lambda x: -x[1]):
        print('  %-28s %3d  %5.1f%%' % (k, v, 100.0 * v / max(1, len(real))))
    print('\n判据核对：')
    _ctl = [r for r in res if r.get('control')]
    print('  ① 阳性对照通过 %d / %d'
          % (sum(1 for r in _ctl if r.get('ok') is True), len(_ctl)))
    _allv = sum(c.values())
    print('  ② 守恒：Σ verdicts %d == 输入区数 %d ⇒ %s'
          % (_allv, len(pairs), 'OK' if _allv == len(pairs) else '✗ **有区没被判定或重复判定**'))
    print('=' * 94)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'rows': res,
               'verdicts': dict(c)},
              open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())