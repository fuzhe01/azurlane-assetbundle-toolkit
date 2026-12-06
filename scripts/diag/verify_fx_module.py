#!/usr/bin/env python3
"""验收：点击涟漪迁入 l2d_fx.js 后仍能生成粒子容器与元素。

判据（读 DOM 载荷，不读"函数存在"）：
- F1 `#l2clickfx` 容器存在（bind 成功挂载）
- F2 调 `__l2ClickFxBurst(x,y)` 后，容器下出现 img 元素
- F3 关闭开关 `__l2ClickFxOn=false` 后再炸，元素数不增（阴性对照）
"""
import json, os, sys, time
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 900), tag='fx')
    ok = True
    try:
        ready = False
        for _ in range(90):
            v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                      "return (g&&typeof window.__l2ClickFxBurst==='function')?1:0})()")
            if str(v).strip() in ('1', 'True'):
                ready = True; break
            time.sleep(1)
        print('就绪:', ready)
        if not ready:
            return 1

        # F1 容器
        n1 = pg.ev("(function(){var h=document.getElementById('l2clickfx');"
                   "return h?('host'+h.children.length):'none';})()")
        print('F1 容器:', n1)
        if str(n1).startswith('host'):
            print('  [PASS] #l2clickfx 已挂载')
        else:
            ok = False; print('  [FAIL] 容器不存在（bind 未生效）')

        # F2 炸一次
        pg.ev("(function(){ window.__l2ClickFxOn=true; window.__l2ClickFxBurst(100,100); return 1; })()")
        time.sleep(0.25)
        c2 = pg.ev("(function(){var h=document.getElementById('l2clickfx');"
                   "return h?h.children.length:-1;})()")
        print('F2 burst 后子元素数:', c2)
        if isinstance(c2, int) and c2 > 0:
            print(f'  [PASS] 生成 {c2} 个粒子元素')
        else:
            ok = False; print('  [FAIL] 未生成粒子')

        # F3 阴性对照：关掉开关
        pg.ev("(function(){ window.__l2ClickFxOn=false; return 1; })()")
        base = pg.ev("(function(){var h=document.getElementById('l2clickfx');"
                     "return h?h.children.length:-1;})()")
        pg.ev("(function(){ window.__l2ClickFxBurst(120,120); return 1; })()")
        time.sleep(0.25)
        after = pg.ev("(function(){var h=document.getElementById('l2clickfx');"
                      "return h?h.children.length:-1;})()")
        print(f'F3 关闭后: {base} -> {after}')
        if after <= base:
            print('  [PASS] 关闭开关后不再生成（阴性对照成立）')
        else:
            ok = False; print('  [FAIL] 关闭开关仍生成')
        pg.ev("(function(){ window.__l2ClickFxOn=true; return 1; })()")
    finally:
        try: cdp_helper.release_page(pg)
        except Exception: pass
    print('\n结论:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
