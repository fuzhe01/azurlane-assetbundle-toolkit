#!/usr/bin/env python3
"""D2 真实点击验证器 —— 唯一能验证「点判定区 → 播游戏里对应动作」的路径。

## 为什么不能复用 eval_behavior_spec.py（审核报告 3）
```
eval_behavior_spec.run_action 的链路：
  ob.fire(area) → window.__l2FireTrigger(area) → __l2ActionFor(name) → fireTrigger → play
⇒ **不过** hitAll / hitAt / pointerdown / ignore_action 门 / clickArmed
⇒ 它只证明「给对了区名，派发层能播对组」，不能证明 D2
⇒ 本脚本走**真实指针事件**：CDP Input.dispatchMouseEvent(mousePressed/mouseReleased)
  命中 → 页面自己的 onDown/onUp 路径 → 与用户手动点击同一条链
```

## 判据（对应 docs/D1-D5_可执行判据.md 的 2a–2e）
```
2a 覆盖   每个可达区都点一次（覆盖率写清分母，不算过的也算进分母）
2b 正确   kind=action         ⇒ 点击后目标组出现在 recorder 日志里
2c 正确   kind=std-convention ⇒ TouchHead→touch_head / Body→touch_body / Special→touch_special
2d 正确   kind=parameter      ⇒ 该区绑定的参数发生变化
2e 阴性   kind=no-entry       ⇒ 点击后 currentGroup **不变**
2f 门控   ignore_action=1 且正在播动作 ⇒ **整下不响应**（真源 startDrag 唯一入口）
```

## 坐标来源
```
__L2_SCREENOF(name) → {n, cx, cy, box, edge}
  cx/cy 是**视口坐标**（内部从 getBoundingClientRect 网格采样，取该区自身地盘内离边缘最远点）
  返回 null ⇒ 该区在 6px 网格上**从未赢过** hitAt ⇒ 标记 UNREACHABLE（本身是重要事实）
```

## 用法
```
py -3 scripts/diag/verify_d2_realclick.py                     # 全部模型、每模型全部可达区
py -3 scripts/diag/verify_d2_realclick.py --models ougen_8,z46_3
py -3 scripts/diag/verify_d2_realclick.py --max-areas 20      # 每模型最多 20 区（先样本）
py -3 scripts/diag/verify_d2_realclick.py --skip-gate         # 不测 2f
```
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

JS_ARM = r"""(()=>{try{
  window.__l2GL=[]; if(window.__l2GLTimer) clearInterval(window.__l2GLTimer);
  window.__l2GLTimer=setInterval(()=>{
    try{ const s=window.__l2StateData&&window.__l2StateData();
         const g=String((s&&s.actionName)||'');
         const L=window.__l2GL;
         if(!L.length || L[L.length-1]!==g) L.push(g);
    }catch(e){}
  },16);
  return 1;}catch(e){return 0}})()"""

JS_STOP = r"""(()=>{try{ if(window.__l2GLTimer){clearInterval(window.__l2GLTimer);window.__l2GLTimer=null;}
  return JSON.stringify(window.__l2GL||[]);}catch(e){return '[]'}})()"""

JS_STATE = r"""(()=>{try{
  const s=window.__l2StateData&&window.__l2StateData();
  return JSON.stringify({group:String((s&&s.actionName)||''),
    pins: (window.__l2PinsOf?window.__l2PinsOf():null)});
}catch(e){return '{}'}})()"""

JS_HITINFO = r"""(()=>{try{
  if(!window.__L2_HITINFO) return '[]';
  return JSON.stringify(window.__L2_HITINFO());}catch(e){return '[]'}})()"""

# ═══ 🔴 2026-11-09 S926：切到**吃屏幕坐标**的出口 ═══
# 缺陷（审核 4-7）：S917 只补了出口，**调用方没切**
#   __L2_HITALL    吃 V 空间（±40）
#   __L2_LOCALHITALL 吃屏幕坐标（clientX/clientY）
# 而这里喂的是 __L2_SCREENOF 的**屏幕坐标** ⇒ 候选恒 [] ⇒ len<2 ⇒ ORDER_NA
# ⇒ 2g 的 verdict 改得再对也永远跑不到（"装好了没接线"第 5 次复发）
JS_HITALL = r"""(()=>{try{
  const f=window.__L2_LOCALHITALL||window.__L2_HITALL; if(!f) return '[]';
  return JSON.stringify(f(%s,%s));}catch(e){return '[]'}})()"""

# 自检：两个出口必须给出不同结果，否则说明坐标系判断要重审
JS_COORD_SELFTEST = r"""(()=>{try{
  const r=document.querySelector('canvas').getBoundingClientRect();
  const x=Math.round(r.left+r.width/2), y=Math.round(r.top+r.height/2);
  const a=(window.__L2_HITALL?window.__L2_HITALL(x,y):null);
  const b=(window.__L2_LOCALHITALL?window.__L2_LOCALHITALL(x,y):null);
  return JSON.stringify({V:a, L:b, differ:JSON.stringify(a)!==JSON.stringify(b)});
}catch(e){return 'ERR '+e}})()"""

JS_SCREENOF = r"""(()=>{try{
  const f=window.__L2_SCREENOF; if(!f) return '{}';
  return JSON.stringify(f('%s'));}catch(e){return '{}'}})()"""

JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"

JS_ERR = r"""(()=>{try{
  const e=window.__l2ErrLog; if(!e) return JSON.stringify({n:0});
  const n=Array.isArray(e)?e.length:Object.keys(e||{}).length;
  return JSON.stringify({n});}catch(x){return '{"n":0}'}})()"""

# ═══ 真源 DragParts 下标（审核报告 12 的判据 2g 需要）═══
# `assistantinfo.lua:159-163`: assistantTouchParts = { "TouchSpecial", "TouchHead", "TouchBody" }
# `live2d.lua:486-488` 按此顺序插入 ⇒ 1-based: Special=1 / Head=2 / Body=3
# `:523-524` 再按 `shipL2dId` 顺序追加配置行的 drawAbleName（去重）⇒ 从 4 起
DP_STD = [('TouchSpecial', 1), ('TouchHead', 2), ('TouchBody', 3)]


def build_dp_index(model, mapdoc):
    """返回 {drawName(小写): 1-based DragParts 下标}，按真源构造顺序。"""
    idx = {n.lower(): v for n, v in DP_STD}
    rows = (mapdoc or {}).get(model) or []
    nxt = 4
    for r in rows:
        d = (r.get('draw') or '').strip()
        if not d:
            continue
        k = d.lower()
        if k in idx:
            continue
        idx[k] = nxt
        nxt += 1
    return idx


STD_EXPECT = {

    'touchhead': 'touch_head',
    'touchbody': 'touch_body',
    'touchspecial': 'touch_special',
}


def jload(raw, default):
    try:
        v = json.loads(raw) if isinstance(raw, str) else default
        return v if v is not None else default
    except Exception:  # noqa: BLE001
        return default


def real_click(pg, x, y):
    """真实指针事件：mousePressed → mouseReleased（与用户点击同一条链）。"""
    for t in ('mousePressed', 'mouseReleased'):
        pg.cmd('Input.dispatchMouseEvent', {
            'type': t, 'x': float(x), 'y': float(y),
            'button': 'left', 'clickCount': 1, 'buttons': 1 if t == 'mousePressed' else 0,
        })
        time.sleep(0.04)


def wait_model(pg, budget=90):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.5)
        try:
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                     "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                     "return !!(c&&m&&(c.getDrawableCount?c.getDrawableCount():1)>0);}"
                     "catch(e){return false}})()") is True:
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def nav(pg, model):
    url = BASE + '?ship=' + model
    pg.cmd('Page.navigate', {'url': url})
    t0 = time.time()
    while time.time() - t0 < 60:
        time.sleep(0.4)
        try:
            if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                     "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                break
        except Exception:  # noqa: BLE001
            pass
    ok = wait_model(pg, budget=60)
    if ok:
        try:
            pg.detach_frames(fps=60)
            pg.require_frames(seconds=1.0)
        except Exception:  # noqa: BLE001
            pass
    return ok


def check_order(pg, x, y, dp_index, cls_of, after_group=''):
    """2g 排序一致性：期望胜者 = 候选集里 DragParts 下标最大者（离线算，不读产品 idx）。"""
    cands = jload(pg.ev(JS_HITALL % (x, y)), [])
    if not isinstance(cands, list) or len(cands) < 2:
        return None, '该点候选 %d 个（<2，排序无可判）' % (len(cands or []))
    best, best_i = None, -1
    for nm in cands:
        v = dp_index.get(str(nm).lower())
        if v is None:
            continue
        if v > best_i:
            best_i, best = v, nm
    if best is None:
        return None, '候选集里没有任何已注册区'
    exp = None
    # S932：用**同一个查表入口**（cls_of），否则补区（小写名）恒 miss ⇒ ORDER_NOEXP 全落空
    c = cls_of(best) if callable(cls_of) else {}

    if c.get('kind') in ('action', 'std-convention'):
        exp = c.get('action') or STD_EXPECT.get(str(best).lower().replace('_', ''))
    # ═══ 🔴 2026-11-09 S919 修：上一版 verdict 只看「离线期望值是否非空」═══
    # ## 缺陷（审核 4-2 指出，与上轮 NameError 同型的假绿灯）
    # ```
    # 旧：verdict = 'PASS' if ov['expect_action'] else 'UNREACHABLE'
    #     ⇒ 只要离线表能算出期望动作就判 PASS，**完全不读实际播放结果**
    #     ⇒ 零区分力，且以 PASS 进入汇总 ⇒ 会报"D2 排序一致性全绿"而实际零验证
    # 旧：且只在 `if v == 'PASS'` 里调用 ⇒ 排序错的点 2b 先 FAIL ⇒ 2g 永远跑不到
    # ```
    # ## 新判据：期望动作 vs **实际播放组**
    # ```
    # expect_action 由离线 DragParts argmax 算出（独立于产品）
    # 实际组 = after_group（本次点击后读到的 currentGroup）
    # 判据 expect_action == after_group ⇒ PASS；不等 ⇒ FAIL（这才是区分力）
    # ```
    if not exp:
        return {'winner': best, 'dp_index': best_i, 'expect_action': None,
                'cands': cands, 'after': after_group}, \
               '候选 %r ⇒ DragParts 最大者 %r(=%d)，但它没有 action ⇒ 不可判' \
               % (cands, best, best_i)
    ok = (str(after_group) == str(exp))
    return {'winner': best, 'dp_index': best_i, 'expect_action': exp,
            'cands': cands, 'after': after_group, 'ok': ok}, \
           '候选 %r ⇒ DragParts 最大者 %r(= %d) 期望 %r；实际播 %r ⇒ %s' \
           % (cands, best, best_i, exp, after_group, '一致' if ok else '不一致')


def classify_one(pg, area_name, kind, action, param, idle_secs=2.2):
    """点一次，返回 (verdict, detail)。"""
    # ═══ S919：每次点击前强制回待机（技能 §28.5：否则上一条动作残留污染 before/seq）═══
    try:
        pg.ev(JS_PLAY % 'idle')
        _t0 = time.time()
        while time.time() - _t0 < 3.4:
            time.sleep(0.3)
            _g = jload(pg.ev(JS_STATE), {}).get('group', '')
            if str(_g).startswith('idle') or not _g:
                break
    except Exception:  # noqa: BLE001
        pass
    before = jload(pg.ev(JS_STATE), {}).get('group', '')
    # ═══ 🔴 2026-11-09 S938：基线必须在**点击之前**读 ═══
    # 缺陷（审核 4-14）：原来在点击后 sleep 2.2s 才读 before_pins，
    # 与 pins 是同帧两次读（中间无任何操作）⇒ 变化恒 False
    # ⇒ 只要 param 在 pins 里就必然 FAIL，比修之前更糟（"键在也 FAIL"）
    _base_state = jload(pg.ev(JS_STATE), {})
    before_pins = _base_state.get('pins') or {}
    so = jload(pg.ev(JS_SCREENOF % area_name), {})
    if not so or so.get('cx') is None:
        return 'UNREACHABLE', 'SCREENOF 返回空 ⇒ 该区在 6px 网格上从未赢过 hitAt'
    pg.ev(JS_ARM)
    real_click(pg, so['cx'], so['cy'])
    time.sleep(idle_secs)
    log = jload(pg.ev(JS_STOP), [])
    after = jload(pg.ev(JS_STATE), {}).get('group', '')
    seq = [g for g in log if g]
    changed = after != before or bool(seq)

    if kind == 'no-entry':
        ok = not changed
        return ('PASS' if ok else 'FAIL'), \
               ('no-entry 应无变化；实得 before=%r seq=%r after=%r' % (before, seq[:4], after))
    if kind in ('action', 'std-convention'):
        exp = action
        if kind == 'std-convention':
            exp = STD_EXPECT.get(str(area_name).lower().replace('_', ''), action)
        if not exp:
            return 'NO_EXPECTATION', 'kind=%s 但无 action 字段' % kind
        ok = exp in seq or after == exp
        return ('PASS' if ok else 'FAIL'), \
               ('期望 %r；实得 seq=%r after=%r（before=%r）' % (exp, seq[:5], after, before))
    if kind == 'parameter':
        pins = jload(pg.ev(JS_STATE), {}).get('pins') or {}
        if not param:
            return 'NO_EXPECTATION', 'kind=parameter 但无 param 字段'
        # ═══ S931 三态（审核 4-11）：pins 出口不存在 ≠ 该参数没写 ═══
        _pins_ok = pg.ev('(()=>{try{return typeof window.__l2PinsOf==="function"}'
                         'catch(e){return false}})()')
        if _pins_ok is not True:
            return 'PRECONDITION_MISSING', \
                   'pins 出口不存在（__l2PinsOf）⇒ 2d 不可观测，**不进 PASS/FAIL**'
        if not isinstance(pins, dict) or not pins:
            return 'PRECONDITION_MISSING', \
                   'pins 为空对象（出口存在但无内容）⇒ 2d 不可观测'
        if str(param) not in pins:
            return 'FAIL', ('参数 %r 不在 pins（键 %d 个）' % (param, len(pins)))
        _chg = (pins.get(str(param)) != before_pins.get(str(param)))
        return ('PASS' if _chg else 'FAIL'), \
               ('参数 %r 在 pins 中；点击前后变化=%s（%r → %r）'
                % (param, _chg, before_pins.get(str(param)), pins.get(str(param))))
    return 'SKIP', '未知 kind=%r' % kind


def gate_test(pg, areas, idle_set):
    """2f：动作播放中，ignore_action=1 的区必须整下不响应。"""
    cands = [a for a in areas if a.get('ignore_action') == 1]
    if not cands:
        return None, '本模型无 ignore_action=1 的区'
    # 先播一个非 idle 动作，制造"播放中"
    playing = None
    for a in areas:
        if a.get('kind') == 'action' and a.get('action'):
            if pg.ev(JS_PLAY % str(a['action'])) is True:
                playing = a['action']
                break
    if not playing:
        return None, '无法进入播放态（没有可播的 action 区）'
    tgt = cands[0]
    so = jload(pg.ev(JS_SCREENOF % tgt['name']), {})
    if not so or so.get('cx') is None:
        return 'UNREACHABLE', '%s 不可达' % tgt['name']
    before = jload(pg.ev(JS_STATE), {}).get('group', '')
    pg.ev(JS_ARM)
    real_click(pg, so['cx'], so['cy'])
    time.sleep(1.2)
    log = jload(pg.ev(JS_STOP), [])
    after = jload(pg.ev(JS_STATE), {}).get('group', '')
    # 真源：被拦 ⇒ 组不许变（仍停在 playing）
    ok = after == before
    return ('PASS' if ok else 'FAIL'), \
           ('播放中(%r) 点 ignore_action=1 的 %s ⇒ 应整下不响应；实得 before=%r after=%r seq=%r'
            % (playing, tgt['name'], before, after, [g for g in log if g][:4]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', default='', help='逗号分隔；空=全库有区的模型')
    ap.add_argument('--max-areas', type=int, default=0, help='每模型最多测几个区（0=全部）')
    ap.add_argument('--skip-gate', action='store_true')
    ap.add_argument('--out', default='.diag/d2_realclick.json')
    a = ap.parse_args()

    mapdoc = {}
    _mp = os.path.join(_ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    if os.path.isfile(_mp):
        mapdoc = json.load(open(_mp, encoding='utf-8'))
    hc = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2', 'hitarea_class.json'),
                        encoding='utf-8'))
    models = [x.strip() for x in a.models.split(',') if x.strip()] or sorted(hc)
    print('=' * 94)
    print('D2 真实点击验证（走 CDP 指针事件 → 页面 onDown/onUp，不经 __l2FireTrigger）')
    print('=' * 94)
    print('模型 %d 个；每模型最多 %s 个区' % (len(models), a.max_areas or '全部'))

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')

    rows = []
    t_all = time.time()
    pg = cdp_helper.open_page(BASE + '?ship=' + models[0], win=(1400, 1000), tag='d2rc')
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, BASE + '?ship=' + models[0],
                                          budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.1fs' % secs)
            return 2

        for mi, model in enumerate(models, 1):
            if not nav(pg, model):
                print('[%d/%d] %-24s 模型未就绪，跳过' % (mi, len(models), model))
                rows.append({'model': model, 'error': 'MODEL_NOT_READY'})
                continue
            infos = jload(pg.ev(JS_HITINFO), [])
            if not infos:
                print('[%d/%d] %-24s __L2_HITINFO 为空' % (mi, len(models), model))
                rows.append({'model': model, 'error': 'NO_HITINFO'})
                continue
            cls = hc.get(model) or {}
            # ═══ 🔴 2026-11-09 S924：修离线表 join 的大小写断层 ═══
            # ## 缺陷（审核 4-4 指出，会让 D2 覆盖率变成可操控的数字）
            # ```
            # hitarea_class 的键 100% 是**大写开头**（TouchDrag21）
            # 而页面 hitAreas 有两个来源：
            #   · model3.json 登记的区 → name = a.Name（原形态 TouchDrag21）⇒ 查得到
            #   · **补区**（moc3 里有、model3 未登记的 TouchDrag*）→ name = id.toLowerCase()
            #     （touchdrag21）⇒ cls.get('touchdrag21') **必然 miss**
            # ⇒ 所有补区 kind=undefined ⇒ classify_one 落到 SKIP
            # ⇒ 而补区正是「我们多出来、游戏没有」的那批（历史 626 条），最需要判
            # ⇒ 它们从分母里消失 ⇒ 覆盖率看起来提高，实际是分母塌陷
            # ```
            _cls_low = {str(k).lower(): v for k, v in cls.items()}

            def _cls_of(nm):
                return cls.get(nm) or _cls_low.get(str(nm).lower()) or {}
            dp_idx = build_dp_index(model, mapdoc)
            areas = []
            for it in infos:
                nm = it.get('name')
                c = _cls_of(nm)
                areas.append({'name': nm, 'kind': c.get('kind'),
                              'action': c.get('action'), 'param': c.get('param'),
                              'ignore_action': c.get('ignore_action')})
            todo = areas[:a.max_areas] if a.max_areas else areas
            print('\n[%d/%d] %-22s 区 %d（本次测 %d）' % (mi, len(models), model,
                                                          len(areas), len(todo)))
            from collections import Counter
            cnt = Counter()
            for i, ar in enumerate(todo, 1):
                v, d = classify_one(pg, ar['name'], ar['kind'], ar['action'], ar['param'])
                cnt[v] += 1
                # 2g 排序一致性：**对所有点都跑**（不再限 PASS —— 审核 4-2：
                # 只在 PASS 上加测等于"用已通过的样本证明判据有效"）
                _so = jload(pg.ev(JS_SCREENOF % ar['name']), {})
                if _so and _so.get('cx') is not None:
                    _after = jload(pg.ev(JS_STATE), {}).get('group', '')
                    ov, od = check_order(pg, _so['cx'], _so['cy'], dp_idx, _cls_of, _after)
                    if ov:
                        if ov.get('expect_action'):
                            cnt['ORDER_' + ('OK' if ov.get('ok') else 'FAIL')] += 1
                            rows.append({'model': model, 'area': ar['name'], 'kind': '2g-order',
                                         'verdict': 'PASS' if ov['ok'] else 'FAIL',
                                         'detail': od, 'winner': ov['winner'],
                                         'dp_index': ov['dp_index'],
                                         'expect_action': ov['expect_action'],
                                         'after': _after})
                        else:
                            cnt['ORDER_NOEXP'] += 1
                    else:
                        # ═══ S926：拆两档（审核 4-7）═══
                        # "探针零候选（传错坐标）" 与 "该点真的只有 1 个候选"
                        # 是两个完全不同的原因，混成一档会互相掩盖
                        _n = 0
                        try:
                            _n = len(jload(pg.ev(JS_HITALL % (_so['cx'], _so['cy'])), []))
                        except Exception:  # noqa: BLE001
                            _n = -1
                        if _n == 0:
                            # 区分「仪器报错伪装成空」与「该点确实无候选」
                            _le = pg.ev('(()=>{try{return String(window.__L2LocalErr||"")}'
                                        'catch(e){return ""}})()')
                            if isinstance(_le, str) and _le.strip():
                                cnt['ORDER_EMPTY_EXC'] += 1
                            else:
                                cnt['ORDER_EMPTY'] += 1
                        elif _n == 1:
                            cnt['ORDER_SINGLE'] += 1
                        else:
                            cnt['ORDER_NA'] += 1
                rows.append({'model': model, 'area': ar['name'], 'kind': ar['kind'],
                             'verdict': v, 'detail': d})
                mark = {'PASS': '✅', 'FAIL': '❌', 'UNREACHABLE': '⊘'}.get(v, '·')
                if v in ('FAIL', 'UNREACHABLE') or i <= 3:
                    print('   %s %-18s %-16s %s' % (mark, ar['name'], ar['kind'], d[:96]))
            # 2f 门控
            if not a.skip_gate:
                idle = jload(pg.ev(
                    "(()=>{try{return JSON.stringify(window.__l2IdleSet?window.__l2IdleSet():[]);}"
                    "catch(e){return '[]'}})()"), [])
                gv, gd = gate_test(pg, areas, set(idle))
                if gv:
                    cnt['GATE_' + gv] += 1
                    rows.append({'model': model, 'area': '(gate)', 'kind': 'ignore_action',
                                 'verdict': gv, 'detail': gd})
                    print('   %s [2f 门控] %s' % ({'PASS': '✅', 'FAIL': '❌'}.get(gv, '·'), gd[:110]))
                else:
                    print('   ⊘ [2f 门控] %s' % gd)
            print('   → %s' % dict(cnt))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    from collections import Counter
    # S931：error 行（MODEL_NOT_READY / NO_HITINFO）单列，**不许**混进 PASS/FAIL/UNREACHABLE
    n_skipped = sum(1 for r in rows if r.get('error'))
    total = Counter(r.get('verdict') for r in rows if not r.get('error'))
    if n_skipped:
        total['SKIPPED_MODEL'] = n_skipped
    print('\n' + '=' * 94)
    print('汇总：%s' % dict(total))
    print('耗时 %.1f 分钟' % ((time.time() - t_all) / 60))
    print('=' * 94)
    out = os.path.join(_ROOT, a.out)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'models': len(models), 'rows': rows, 'summary': dict(total),
               'note': ('真实 CDP 指针事件；不经 __l2FireTrigger。'
                        'UNREACHABLE = SCREENOF 网格上从未赢过 hitAt')},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0 if not total.get('FAIL') else 1


if __name__ == '__main__':
    sys.exit(main())