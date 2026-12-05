"""验证「起点不能向左」机制的纯函数级判据（真源 L907-925 vs 我们的 _relFix）。

## 机制（真源 live2ddrag.lua L907-925）
```lua
fixParameterTargetValue(v, range, rangeAbs, dragDirect):
    if v < 0 and dragDirect == 1 then v = 0      -- 累加结果为负 ⇒ 归零
    elseif v > 0 and dragDirect == 2 then v = 0
    if rangeAbs then v = math.abs(v) end
    if v < range[1] then v = range[1]
    elseif range[2] < v then v = range[2] end
    return v
```
`v` 是**累加结果**（`parameterTargetValue + Δ`），不是增量。

⇒ touch_drag27（drag_direct=1, range_abs=1, range=[-999,999]）：
    target=0 点左(-1):  0+(-1) = -1 → v<0 且 dd=1 → 0     ⇒ **不动**（起点无法向左）
    target=1 点左(-1):  1+(-1) =  0 → 不归零 → 0          ⇒ 生效（1→0）
    target=2 点左(-1):  2+(-1) =  1 → 1                    ⇒ 生效（2→1）
    target=3 点左(-1):  3+(-1) =  2 → 2                    ⇒ 生效（3→2）

## 本轮要做的是**系统化**：不再靠现象反推，而是把真源函数逐条列成表，
## 每条的输入输出都用纯函数穷举验证我们是否等价。
"""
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

# 纯函数级：真源公式（Python 侧算一遍）
def lua_fix(v, rng, range_abs, drag_direct):
    if v < 0 and drag_direct == 1:
        v = 0
    elif v > 0 and drag_direct == 2:
        v = 0
    if range_abs:
        v = abs(v)
    if v < rng[0]:
        v = rng[0]
    elif rng[1] < v:
        v = rng[1]
    return v


# 页面侧：调我们的 __l2RelFix（同一个 _relFix 函数）
JS_FIX = r"""
(function(cases){
  try{
    var out=[];
    if(typeof window.__l2RelFix!=='function') return 'no exit';
    var row={ range:[-999,999], range_abs:1, drag_direct:1, parameter:'touch_drag27' };
    cases.forEach(function(c){ out.push(window.__l2RelFix(c, row)); });
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})((%s))
"""


def main():
    print('== 「起点不能向左」机制：真源公式 vs 我们的 _relFix ==')
    print()
    rng = [-999, 999]
    range_abs = 1
    dd = 1

    cases = [-1, 0, 1, 2, 3, 4, 5]
    print('  真源公式（live2ddrag.lua L907-925）逐输入：')
    expect = []
    for v in cases:
        out = lua_fix(v, rng, range_abs, dd)
        expect.append(out)
        print('    输入 v=%-3d → %-3d' % (v, out))

    print()
    print('  语义解读（v 是累加结果 = target + Δ）：')
    print('    target=0 点左: 0+(-1) = -1 → 归零 0  ⇒ **不动**（起点无法向左）')
    print('    target=1 点左: 1+(-1) =  0 → 0        ⇒ 1→0')
    print('    target=2 点左: 2+(-1) =  1 → 1        ⇒ 2→1')
    print('    target=3 点左: 3+(-1) =  2 → 2        ⇒ 3→2')

    tab = Tab(URL)
    try:
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        time.sleep(3)

        r = tab.ev(JS_FIX % json.dumps(cases))
        print()
        print('  我们的 __l2RelFix 输出:', r)
        if not r or r.startswith('no ') or r.startswith('ERR'):
            print('  ⚠ 出口不可用:', str(r)[:120])
            return
        got = json.loads(r)
        print()
        print('  %-8s %-8s %-8s %s' % ('输入', '真源', '我们', '一致'))
        allok = True
        for v, e, g in zip(cases, expect, got):
            same = (e == g)
            if not same:
                allok = False
            print('  %-8d %-8d %-8s %s' % (v, e, g, '✅' if same else '❌'))
        print()
        if allok:
            print('  ✅ 该机制我们与真源**逐输入等价**（不是靠现象反推，是函数级穷举）')
        else:
            print('  ❌ 存在不等价输入，需修 _relFix')
    finally:
        tab.close()


if __name__ == '__main__':
    main()
