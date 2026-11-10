#!/usr/bin/env python3
"""S990：诊断 `FAIL-C 桶`（点了没播，seq 只有 idle）的根因 —— 区分「没派发」与「派发了但没播」。

## 为什么需要这个探针（D2 的 43/48 条 FAIL 都是这一类）
```
detail 全是「期望 X；实得 seq=['idle'] after='idle'」
⇒ 点击后组名**一次都没变**（连错误组都没播）
已知反例：aijier_3/TouchIdle 期望 touch_idle，而 S954 注释里记过
          「被点区 action == 正在播的组」⇒ 那次旧的 GATE_PASS 零区分力
```

## 三步定位（每一步的判据都落在**载荷**上，不读状态标签）
```
① `__l2ActionFor(区名)` 返回什么？
   · null / 无 action 字段 ⇒ 该区在 ACTION_MAP 里没有可播动作 ⇒ **没派发**（配置侧）
   · 有 action 但 ignore_action=1 ⇒ 点击时若"在播非待机"会被门拦住 ⇒ 读此刻的播放组
② `__l2play(该 action)` 直接播一次 ⇒ 组名变不变？
   · 变 ⇒ 动作本身可用 ⇒ 问题在派发链（hitAt → onUp → fireTrigger）
   · 不变 ⇒ 该组名播不了（缺 motion / 空动作）⇒ 资源侧
③ 真实点击（CDP 指针事件）后再读组名 + 读 `__l2ErrLog`
   · 点击前组名 == 点击后组名 且 ② 能播 ⇒ **派发链断了**（产品缺陷，要看 onDown/onUp）
```

用法：
  py -3 scripts/diag/diag_fail_noaction.py --models chaijun_5 --areas TouchDrag1,TouchDrag2
  py -3 scripts/diag/diag_fail_noaction.py --models chaijun_5 --areas TouchDrag1 --auto
     （--auto：从 .diag/fail_buckets.json 取 B 桶样本）
"""
import argparse
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_STATE = r"""(()=>{try{const s=window.__l2StateData&&window.__l2StateData();
  return JSON.stringify({group:(s&&s.group)||''});}catch(e){return '{}'}})()"""
JS_ACTION = r"""(()=>{try{
  const f=window.__l2ActionFor;
  if(typeof f!=='function') return JSON.stringify({err:'NO_ACTIONFOR'});
  return JSON.stringify(f(%s)||null);}catch(e){return JSON.stringify({err:String(e)})}})()"""
JS_PLAY = r"""(()=>{try{return window.__l2play? !!window.__l2play(%s) : 'NO_ENTRY';}
catch(e){return 'EXC '+e}})()"""
JS_SCREENOF = r"""(()=>{try{
  const f=window.__L2_SCREENOF;
  if(typeof f!=='function') return '"NO_EXIT"';
  return JSON.stringify(f(%s));}catch(e){return JSON.stringify({err:String(e)})}})()"""
JS_ERRLOG = r"""(()=>{try{
  const f=window.__l2ErrLog;
  if(typeof f!=='function') return '[]';
  const a=f()||[]; return JSON.stringify(a.slice(-8));}catch(e){return '[]'}})()"""


def jload(raw, default=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (
            default if default is not None else {})
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


def wait_model(pg, budget=90):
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
    try:
        pg.ev("(()=>{try{const u=new URL(location.href);"
              "u.searchParams.set('ship',%r);location.href=u.toString();return true}"
              "catch(e){return false}})()" % model)
    except Exception:  # noqa: BLE001
        pass
    time.sleep(1.0)
    return wait_model(pg)


def diag_one(pg, model, area):
    print('\n=== %s / %s ===' % (model, area))
    out = {'model': model, 'area': area}
    # --- S990 fix: must return to idle before reading state ---
    # v1 read __l2StateData().group immediately -> 4/5 samples got '' (no state yet)
    # while verify_d2_realclick.classify_one does play(idle) + poll at its start.
    # Without this step, an empty group is misread as 'resource side cannot play'
    # -- the 11th time an instrument problem was recorded as a product problem.
    pg.ev(JS_PLAY % "'idle'")
    time.sleep(1.8)
    # ① ACTION_MAP 返回什么
    am = jload(pg.ev(JS_ACTION % ("'%s'" % area)), {})
    out['action_for'] = am
    if am.get('err'):
        print('  ① __l2ActionFor 失败：%s' % am['err'])
        return out
    if not am:
        print('  ① __l2ActionFor → **null** ⇒ 该区在 ACTION_MAP 里没有可播动作'
              '（配置侧 ⇒ 派发了也不会播）')
    else:
        print('  ① __l2ActionFor → %s' % json.dumps(am, ensure_ascii=False)[:200])
    st0 = jload(pg.ev(JS_STATE), {})
    print('     点击前组名 = %r' % st0.get('group'))
    # ② 直接播该 action
    act = (am or {}).get('action')
    if act:
        pr = pg.ev(JS_PLAY % ("'%s'" % act))
        time.sleep(1.6)
        st1 = jload(pg.ev(JS_STATE), {})
        out['direct_play'] = {'play_ret': pr, 'after': st1.get('group')}
        print('  ② 直接播 %r → play=%r；组名变 %r' % (act, pr, st1.get('group')))
        pg.ev(JS_PLAY % "'idle'")
        time.sleep(1.0)
    # ③ 真实点击
    so = jload(pg.ev(JS_SCREENOF % ("'%s'" % area)), {})
    if so == 'NO_EXIT' or not isinstance(so, dict) or so.get('cx') is None:
        print('  ③ SCREENOF 无点（%r）⇒ 该区此刻不可达，本条跳过' % (so,))
        out['click'] = {'skip': 'unreachable'}
        return out
    before = jload(pg.ev(JS_STATE), {}).get('group', '')
    # 真实 CDP 指针事件
    for t, extra in (('mousePressed', {'button': 'left', 'clickCount': 1}),
                     ('mouseReleased', {'button': 'left', 'clickCount': 1})):
        pg.cmd('Input.dispatchMouseEvent', {'type': t, 'x': so['cx'], 'y': so['cy'],
                                            'buttons': 1, **extra})
        time.sleep(0.06)
    time.sleep(1.8)
    after = jload(pg.ev(JS_STATE), {}).get('group', '')
    errs = jload(pg.ev(JS_ERRLOG), [])
    out['click'] = {'at': [so['cx'], so['cy']], 'before': before, 'after': after,
                    'errlog': errs}
    print('  ③ 真实点击 (%d,%d)：%r → %r' % (so['cx'], so['cy'], before, after))
    if errs:
        print('     __l2ErrLog 末 8 条：%s' % json.dumps(errs, ensure_ascii=False)[:220])
    # ④ 结论
    print('\n  ④ 结论：')
    if not am:
        print('     **配置侧**：该区无动作可播（ACTION_MAP 无）⇒ 不是派发问题')
    elif out.get('direct_play', {}).get('after') == act and after == before:
        print('     **派发链断了**：动作本身能播（② 组名变了），但真实点击没播')
    elif out.get('direct_play') and out['direct_play'].get('after') != act:
        print('     **资源侧**：连直接播都不变组名 ⇒ 该 action 播不了（缺 motion/空动作）')
    elif after == before:
        print('     **未定**：需看 __l2ErrLog 与 onDown/onUp 的派发条件')
    else:
        print('     本次点击**已播**（%r）⇒ 该区在 FAIL 桶里可能是几何漂移' % after)
    pg.ev(JS_PLAY % "'idle'")
    time.sleep(0.8)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', default='')
    ap.add_argument('--areas', default='')
    ap.add_argument('--auto', action='store_true', help='从 .diag/fail_buckets.json 取 B 桶样本')
    ap.add_argument('--limit', type=int, default=6)
    ap.add_argument('--out', default='.diag/fail_noaction.json')
    a = ap.parse_args()

    pairs = []
    if a.auto:
        p = os.path.join(_ROOT, '.diag', 'fail_buckets.json')
        d = json.load(open(p, encoding='utf-8'))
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
    print('FAIL 根因诊断：%d 个区（%s）' % (len(pairs), '  '.join('%s/%s' % p for p in pairs)))
    print('=' * 94)

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    res = []
    pg = cdp_helper.open_page(BASE + '?ship=' + pairs[0][0], win=(1400, 1000), tag='fnoact')
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, BASE + '?ship=' + pairs[0][0],
                                          budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.1fs' % secs)
            return 2
        cur = None
        for m, ar in pairs:
            if m != cur:
                if not nav(pg, m):
                    print('[%s] 未就绪，跳过' % m)
                    continue
                cur = m
            res.append(diag_one(pg, m, ar))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass
    json.dump(res, open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n落盘: %s' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())