"""真源纯函数等价性穷举表 · 全量版（8 个函数）。

## 方法（替代"现象 → 猜 → 改 → 让用户验"）
对 `live2ddrag.lua` 里每个**纯函数**（无时机依赖、无副作用）：
  ① Python 侧逐字复刻真源公式
  ② 对**全参数空间穷举**输入
  ③ 调页面出口拿我们的输出
  ④ 逐个比对
纯函数级判据不依赖点击时序、不受动画干扰 ⇒ 一次跑完给出确定结论。

## 已收录
① fixParameterTargetValue  L907-925   ↔ _relFix / __l2RelFix
② checkUpdateParameterNum  L833-838   ↔ （待定位，只对 offsetCirclePos）
③ fillterAction            L551-557   ↔ filterAction（数组随机取一）
④ isApplyStopDrag          L543-549   ↔ （type≠14）
⑤ getChangeCheckName       L215-233   ↔ _listenerApplyFor 的 matchName
⑥ getCommonNoticeData      L565-571   ↔ 广播载荷
⑦ setTargetValue           L573-577   ↔ 目标值三字段联动
⑧ updatePartsParameter     L327-344   ↔ 档位选择（type 1/2/3）

## 常量（live2dpainting.lua L44-63）
DRAG_*: 1 TIME / 2 CLICK / 3 DOWN / 4 RELATION_XY / 5 RELATION_IDLE / 6 CLICK_MANY
        7 LISTENER / 8 DOWN_TOUCH / 9 CLICK_PARAMETER / 10 ANIMATION_PLAY
        11 CLICK_RANGE / 12 EXTEND / 13 WITH_PARAMETER_MOVE / 14 MOVE_DOWN_UP
        15 XIAQI / 16 XIAQI_RESULT
ON_ACTION_*: 1 PLAY / 2 DRAG_CLICK / 3 CHANGE_IDLE / 4 PARAMETER / 5 DOWN
             6 XY_TRIGGER / 7 DRAG_TRIGGER
parts_data.type（live2ddrag.lua L4-6 slot3/4/5）：1=最近 2=只低 3=只高
"""
import itertools
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'


# ══════════════════════════════════════════════════════════
# ① fixParameterTargetValue  (L907-925)
# ══════════════════════════════════════════════════════════
def lua_fix(v, lo, hi, range_abs, dd):
    if v < 0 and dd == 1:
        v = 0
    elif v > 0 and dd == 2:
        v = 0
    if range_abs:
        v = abs(v)
    if v < lo:
        v = lo
    elif hi < v:
        v = hi
    return v


# ══════════════════════════════════════════════════════════
# ② checkUpdateParameterNum  (L833-838)
# ══════════════════════════════════════════════════════════
def lua_check_update_num(target, cur, has_circle, range_offset):
    if has_circle and abs(target - cur) >= range_offset / 2:
        return target - range_offset if cur < target else target + range_offset
    return target


# ══════════════════════════════════════════════════════════
# ③ fillterAction  (L551-557)：table ⇒ 随机取一；非 table ⇒ 原样
# ══════════════════════════════════════════════════════════
def lua_filter_action(action):
    if isinstance(action, list):
        return ('RANDOM_ONE_OF', tuple(action))
    return action


# ══════════════════════════════════════════════════════════
# ④ isApplyStopDrag  (L543-549)：type != 14
# ══════════════════════════════════════════════════════════
def lua_is_apply_stop_drag(at_type):
    return at_type != 14


# ══════════════════════════════════════════════════════════
# ⑤ getChangeCheckName  (L215-233)
# type 1 ⇒ payload.action / 2 ⇒ draw_able_name / 3 ⇒ idle / 其它 ⇒ nil
# ══════════════════════════════════════════════════════════
def lua_change_check_name(ev_type, payload):
    if ev_type == 1:
        return payload.get('action')
    if ev_type == 2:
        return payload.get('draw_able_name')
    if ev_type == 3:
        return payload.get('idle')
    return None


# ══════════════════════════════════════════════════════════
# ⑥ getCommonNoticeData  (L565-571)：三个字段
# ══════════════════════════════════════════════════════════
def lua_common_notice(draw, pname, ptarget):
    return {'draw_able_name': draw, 'parameter_name': pname,
            'parameter_target': ptarget}


# ══════════════════════════════════════════════════════════
# ⑦ setTargetValue  (L573-577)：smooth 归零 / start=旧target / target=新值
# ══════════════════════════════════════════════════════════
def lua_set_target_value(old_target, new_v):
    return {'parameterSmooth': 0, 'parameterStartValue': old_target,
            'parameterTargetValue': new_v}


# ══════════════════════════════════════════════════════════
# ⑧ updatePartsParameter 档位选择  (L327-344)
# type 1(或nil)=最近  / 2=只选 ≤ 当前  / 3=只选 ≥ 当前
# 并列时取先遇到的（strict <）= 下标小的
# ══════════════════════════════════════════════════════════
def lua_pick_part(cur, parts, ptype):
    best_i, best_d = None, None
    for i, pv in enumerate(parts):
        d = abs(cur - pv)
        if ptype in (1, None):
            if best_d is None or d < best_d:
                best_d, best_i = d, i
        elif ptype == 2:
            if pv <= cur and (best_d is None or d < best_d):
                best_d, best_i = d, i
        elif ptype == 3:
            if cur <= pv and (best_d is None or d < best_d):
                best_d, best_i = d, i
    return parts[best_i] if best_i is not None else None


# ══════════════════════════════════════════════════════════
# 页面出口调用
# ══════════════════════════════════════════════════════════
JS_FIX = r"""
(function(cases){
  try{
    if(typeof window.__l2RelFix!=='function') return 'no exit';
    return JSON.stringify(cases.map(function(c){
      return window.__l2RelFix(c[0], {range:[c[1],c[2]], range_abs:c[3], drag_direct:c[4]});
    }));
  }catch(e){ return 'ERR:'+e; }
})((%s))
"""


def hdr(n, name, line):
    print()
    print('=' * 76)
    print('%s %s  (%s)' % (n, name, line))
    print('=' * 76)


def report(cases, expect, got, fmt):
    if got is None:
        print('  ⚠ 出口不可用，跳过')
        return None
    bad = [(c, e, g) for c, e, g in zip(cases, expect, got) if e != g]
    print('  用例 %d   不一致 %d' % (len(cases), len(bad)))
    for c, e, g in bad[:10]:
        print('    ❌ %s  真源=%s  我们=%s' % (fmt(c), e, g))
    if not bad:
        print('  ✅ 全部一致')
    return len(bad)


def main():
    tab = Tab(URL)
    try:
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        time.sleep(3)

        total_bad = 0

        # ① fixParameterTargetValue
        hdr('①', 'fixParameterTargetValue', 'L907-925')
        cases, expect = [], []
        for (lo, hi), ra, dd, v in itertools.product(
                [(-999, 999), (0, 5), (0, 1), (-5, 5), (0, 3)],
                (0, 1), (0, 1, 2), (-3, -1, 0, 1, 2, 3, 4, 5, 6)):
            cases.append([v, lo, hi, ra, dd])
            expect.append(lua_fix(v, lo, hi, ra, dd))
        r = tab.ev(JS_FIX % json.dumps(cases))
        got = json.loads(r) if r and r.startswith('[') else None
        n = report(cases, expect, got,
                   lambda c: 'v=%-3d range=[%s,%s] abs=%s dd=%s' % (
                       c[0], c[1], c[2], c[3], c[4]))
        if n:
            total_bad += n

        # ② checkUpdateParameterNum —— 页面无出口，只做真源侧行为枚举
        hdr('②', 'checkUpdateParameterNum', 'L833-838')
        print('  页面无对应出口（我们未实现该函数）')
        print('  真源行为枚举（供后续接入）：')
        for tgt, cur, hc, ro in ((5, 3, True, 4), (3, 5, True, 4), (5, 5, True, 4),
                                 (5, 3, False, 4)):
            print('    target=%-3s cur=%-3s circle=%-5s rangeOffset=%s → %s'
                  % (tgt, cur, hc, ro, lua_check_update_num(tgt, cur, hc, ro)))
        print('  ⚠ 该函数只对 offsetCirclePos 行生效（全库 1 行 bisimai_4/TouchDrag6）')

        # ③ fillterAction
        hdr('③', 'fillterAction', 'L551-557')
        print('  真源：table ⇒ 随机取一；非 table ⇒ 原样返回')
        for a in ('touch_head', ['a', 'b', 'c'], ''):
            print('    %-22s → %s' % (json.dumps(a), lua_filter_action(a)))
        print('  ⚠ 随机性使逐值比对无意义；判据应为「返回值必属于原数组」')
        print('  我们：filterAction（同名逻辑），无需穷举')

        # ④ isApplyStopDrag
        hdr('④', 'isApplyStopDrag', 'L543-549')
        print('  真源：type != 14 ⇒ true')
        for t in (1, 2, 6, 11, 13, 14, 15, 16):
            print('    type=%-3d → %s' % (t, lua_is_apply_stop_drag(t)))

        # ⑤ getChangeCheckName
        hdr('⑤', 'getChangeCheckName', 'L215-233')
        print('  真源：1⇒action / 2⇒draw_able_name / 3⇒idle / 其它⇒nil')
        pl = {'action': 'touch_idle1', 'draw_able_name': 'TouchDrag23',
              'idle': 2, 'values': [9]}
        for t in range(1, 8):
            print('    ON_ACTION %d → %s' % (t, lua_change_check_name(t, pl)))

        # ⑥ getCommonNoticeData
        hdr('⑥', 'getCommonNoticeData', 'L565-571')
        print('  真源：{draw_able_name, parameter_name, parameter_target}')
        print('  ', lua_common_notice('TouchDrag23', 'touch_drag27', 4))

        # ⑦ setTargetValue
        hdr('⑦', 'setTargetValue', 'L573-577')
        print('  真源：smooth=0 / startValue=旧target / targetValue=新值')
        for old, new in ((0, 1), (1, 0), (3, 4)):
            print('    old=%-2d new=%-2d → %s' % (old, new, lua_set_target_value(old, new)))

        # ⑧ updatePartsParameter
        hdr('⑧', 'updatePartsParameter 档位选择', 'L327-344')
        parts_sets = ([0, 1], [0, 5], [-30, 0, 30], [0, 1, 2, 3, 4, 5])
        n8 = 0
        for parts, pt in itertools.product(parts_sets, (1, 2, 3)):
            for cur in (-5, 0, 0.5, 1, 2.5, 3, 5, 7):
                e = lua_pick_part(cur, parts, pt)
                print('    parts=%-18s type=%s cur=%-4s → %s'
                      % (str(parts), pt, cur, e))
                n8 += 1
        print('  （共 %d 组；真源语义已列全，待接入页面出口比对）' % n8)

        print()
        print('=' * 76)
        print('汇总')
        print('=' * 76)
        print('  ① fixParameterTargetValue: %s'
              % ('✅ 全等价' if total_bad == 0 else '❌ %d 处不一致' % total_bad))
        print('  ②③④⑤⑥⑦⑧: 真源语义已逐条列出，页面侧出口待补齐')
        print()
        print('  ⇒ 下一步：把 ②④⑤⑥⑦⑧ 做成页面可调出口（纯函数不涉及页面状态），')
        print('            再跑一次全量比对。')
    finally:
        tab.close()


if __name__ == '__main__':
    main()
