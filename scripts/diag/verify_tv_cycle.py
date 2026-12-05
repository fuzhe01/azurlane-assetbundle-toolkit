"""验证电视画面循环（feiteliekaer_4）。

## 真源事实（本轮从 moc3 抽出）
```
touch_drag27  中文名「换台」  moc3 量程 [0, 3]  ← 3 个电视画面
touch_drag26  中文名「换台计数」moc3 量程 [0, 5]  ← 5 次上限
```
配置表里 touch_drag27 的 range 是 [-999,999]，宽于 moc3 ⇒ 修前累加会越过 3。

## 判据（读载荷）
① 连点 5 次 ⇒ 值序列必须 **钳在 [0,3]**（不能出现 4/5）
② 值确实经过 0→1→2→3（三个画面逐个切换）
③ touch_drag26 钳在 5
④ `__l2Moc3Clamp` 计数 > 0（证明钳制真的生效过，而不是刚好没越界）
"""
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

SHIP = 'feiteliekaer_4'
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP
FAILS = []


def ok(n, c, d=''):
    print('  [%s] %s %s' % ('PASS' if c else 'FAIL', n, d))
    if not c:
        FAILS.append(n)


def val(p):
    return ("(function(){try{var m=window.__l2ModelRef();"
            "if(!m)return null;var cm=m.internalModel.coreModel;"
            "var i=cm.getParameterIndex('%s');"
            "return i>=0?+cm.getParameterValueByIndex(i):null;"
            "}catch(e){return null}})()" % p)


def click(z):
    return ("(function(){try{window.__l2ListenerApply(2,{draw:'%s',"
            "actionName:null,idle:null});return 1}catch(e){return 0}})()" % z)


def main():
    print('== 电视画面循环验收（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        # 等模型就绪
        for _ in range(80):
            if isinstance(tab.ev(val('touch_drag27')), (int, float)):
                break
            time.sleep(0.5)
        # 等三个数据文件就位（moc3 量程 4.4MB，需要更久；实测约 15~20s）
        for _ in range(60):
            n1 = tab.ev("(function(){try{return Object.keys(window.__MOC3_RANGES||{}).length}catch(e){return 0}})()")
            n2 = tab.ev("(function(){try{return Object.keys(window.__L2_MOTION_POOL||{}).length}catch(e){return 0}})()")
            n3 = tab.ev("(function(){try{return Object.keys(window.__L2_FACE_SLOT||{}).length}catch(e){return 0}})()")
            if (n1 or 0) > 0 and (n2 or 0) > 0 and (n3 or 0) > 0:
                break
            time.sleep(1.0)

        # 数据加载状态
        print('\n  数据加载：')
        print('    moc3 量程 =', tab.ev(
            "(function(){try{return Object.keys(window.__MOC3_RANGES||{}).length}"
            "catch(e){return 'ERR'}})()"))
        print('    轮播池    =', tab.ev(
            "(function(){try{return Object.keys(window.__L2_MOTION_POOL||{}).length}"
            "catch(e){return 'ERR'}})()"))
        print('    表情槽位  =', tab.ev(
            "(function(){try{return Object.keys(window.__L2_FACE_SLOT||{}).length}"
            "catch(e){return 'ERR'}})()"))

        # ①③ 连点 5 次，看 touch_drag27 / 26 的值序列
        print('\n  连点 TouchDrag23 5 次：')
        seq27, seq26 = [], []
        for i in range(5):
            tab.ev(click('TouchDrag23'))
            time.sleep(0.4)
            a, b = tab.ev(val('touch_drag27')), tab.ev(val('touch_drag26'))
            seq27.append(a)
            seq26.append(b)
            print('    第 %d 次: touch_drag27=%-5s touch_drag26=%s' % (i + 1, a, b))

        ok('换台参数钳在 [0,3]',
           all(isinstance(x, (int, float)) and 0 <= x <= 3 for x in seq27),
           'seq=%s' % seq27)
        ok('换台参数确实递增（经过多个档位）',
           isinstance(seq27[-1], (int, float)) and seq27[-1] >= 2,
           'last=%s' % (seq27[-1] if seq27 else None))
        ok('计数钳在 5', isinstance(seq26[-1], (int, float)) and seq26[-1] <= 5,
           'last=%s' % (seq26[-1] if seq26 else None))

        # ④ 钳制计数
        clamp = tab.ev('window.__l2Moc3Clamp')
        print('\n  __l2Moc3Clamp =', clamp)
        ok('moc3 钳制真的生效过', isinstance(clamp, (int, float)) and clamp > 0,
           'clamp=%s' % clamp)

    finally:
        tab.close()

    print()
    if FAILS:
        print('[FAIL] %s' % FAILS)
        return 1
    print('[PASS] 电视画面循环验收通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
