"""验证累加机制（feiteliekaer_4 电视切换）。

## 判据（读载荷，不读标签）
① 连点 `TouchDrag23`(右) N 次 ⇒ `touch_drag27` 的 **core 值** = N（累加）
② 点 `TouchDrag24`(左) 1 次 ⇒ 值 -1（左右都生效；这正是用户报的"点左无效"）
③ `touch_drag26`（range=[0,5]）连点 7 次 ⇒ 钳在 **5**（上界来自数据，非写死）
④ 阴性对照：清空持久表 ⇒ 值回落（证明表是真来源）

## 为什么要逐次采样
早期版本只在最后读一次，而"只生效一次"与"累加到 3"在只读一次时**看起来一样**
（都是非零）⇒ 判据没有区分力。逐次采样能直接看出 1→2→3 的递增。
"""
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

SHIP = os.environ.get('ACC_SHIP', 'feiteliekaer_4')
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP
FAILS = []


def ok(name, cond, detail=''):
    print('  [%s] %s %s' % ('PASS' if cond else 'FAIL', name, detail))
    if not cond:
        FAILS.append(name)


def jsv(p):
    return ("(function(){try{"
            "var m=window.__l2ModelRef();"
            "if(!m) return 'null';"
            "var cm=m.internalModel.coreModel;"
            "var i=cm.getParameterIndex('%s');"
            "return i>=0?+cm.getParameterValueByIndex(i):'no';"
            "}catch(e){return 'ERR:'+e}})()" % p)


def click(zone):
    return ("(function(){try{"
            "window.__l2ListenerApply(2,{draw:'%s',actionName:null,idle:null});"
            "return 1}catch(e){return 'ERR:'+e}})()" % zone)


def main():
    print('== 累加机制验收（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        # 等模型 + 参数就绪
        v = None
        for _ in range(80):
            v = tab.ev(jsv('touch_drag27'))
            if isinstance(v, (int, float)):
                break
            time.sleep(0.5)
        ok('模型就绪', isinstance(v, (int, float)), 'touch_drag27=%s' % v)
        if not isinstance(v, (int, float)):
            return print_result()

        # ① 连点右 3 次 ⇒ 逐次递增
        print('\n  连点 TouchDrag23（右）3 次：')
        seq = []
        for i in range(3):
            tab.ev(click('TouchDrag23'))
            time.sleep(0.45)
            cur = tab.ev(jsv('touch_drag27'))
            seq.append(cur)
            print('    第 %d 次: touch_drag27=%s' % (i + 1, cur))
        ok('累加逐次递增 (1,2,3)', seq == [1, 2, 3], 'seq=%s' % seq)

        # ② 点左 ⇒ -1
        base = tab.ev(jsv('touch_drag27'))
        tab.ev(click('TouchDrag24'))
        time.sleep(0.5)
        after = tab.ev(jsv('touch_drag27'))
        print('\n  点 TouchDrag24（左）1 次: %s -> %s' % (base, after))
        ok('左键生效（值 -1）', isinstance(after, (int, float))
           and abs(after - (base - 1)) < 0.01, '%s -> %s' % (base, after))

        # ③ touch_drag26 range=[0,5] 连点 7 次 ⇒ 钳在 5
        print('\n  touch_drag26（range=[0,5]）连点 7 次：')
        for _ in range(7):
            tab.ev(click('TouchDrag23'))
            time.sleep(0.28)
        v26 = tab.ev(jsv('touch_drag26'))
        print('    touch_drag26 = %s' % v26)
        ok('range 钳制到 5（上界来自数据）',
           isinstance(v26, (int, float)) and abs(v26 - 5) < 0.01, 'got %s' % v26)

        # ④ 阴性对照：清空持久表 ⇒ 回落
        before_clear = tab.ev(jsv('touch_drag27'))
        tab.ev("(function(){try{"
               "window.__l2DragTarget=Object.create(null);"
               "return 1}catch(e){return 0}})()")
        time.sleep(0.8)
        after_clear = tab.ev(jsv('touch_drag27'))
        print('\n  清空持久表: touch_drag27 %s -> %s' % (before_clear, after_clear))
        ok('清表后回落（表是真来源）',
           isinstance(after_clear, (int, float))
           and isinstance(before_clear, (int, float))
           and after_clear != before_clear,
           '%s -> %s' % (before_clear, after_clear))

    finally:
        tab.close()

    return print_result()


def print_result():
    print()
    if FAILS:
        print('[FAIL] %d 项: %s' % (len(FAILS), FAILS))
        return 1
    print('[PASS] 累加机制验收通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
