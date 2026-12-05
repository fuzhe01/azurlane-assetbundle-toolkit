"""验证 PART_SNAP_TYPES 改空映射后行为正确（缺省走 nearest，显式 type 不吸附）。

## 正确的调用形状（从 L15780-15801 读出）
```js
updatePartsParameter(cfg, from, out)
  cfg = { parts_data: { parts: [...], type: <可选> }, param: '<参数名>' }
  from = 当前连续值
  out  = 本帧输出值（用于日志判重）
```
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

CALL = r"""
(function(parts, type, from, out, pid){
  try{
    if(typeof window.__updatePartsParameter!=='function') return 'no exit';
    var pd = {parts: parts};
    if(type !== null) pd.type = type;
    var cfg = {parts_data: pd, param: pid};
    var r = window.__updatePartsParameter(cfg, from, out);
    return JSON.stringify(r);
  }catch(e){ return 'ERR:'+e; }
})(%s,%s,%f,%f,'%s')
"""


def main():
    print('== PART_SNAP_TYPES 改空映射后的行为验证 ==')
    print('   parts=[-30,0,30]（touch_drag28 的真实数据）')
    print()
    tab = Tab(URL)
    try:
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        time.sleep(2.5)
        print('  出口:', tab.ev('typeof window.__updatePartsParameter'))
        print()

        print('  ── 缺省 type（应走 nearest，吸附半径 0.05）──')
        parts = '[-30,0,30]'
        for f in (-30, -29.9, -29.5, -0.02, 0, 0.03, 29.97, 30):
            r = tab.ev(CALL % (parts, 'null', f, f, 'touch_drag28'))
            mark = '吸附' if r not in ('null', 'no exit') else '不吸附（离档位>0.05）'
            print('    from=%-8s → %-8s  %s' % (f, r, mark))

        print()
        print('  ── 显式 type=1（应一律不吸附）──')
        for f in (0, 1, 30):
            r = tab.ev(CALL % (parts, '1', f, f, 'touch_drag28'))
            print('    from=%-8s → %s' % (f, r))

        print()
        print('  ── 显式 type=2（应一律不吸附）──')
        for f in (0, 1, 30):
            r = tab.ev(CALL % (parts, '2', f, f, 'touch_drag28'))
            print('    from=%-8s → %s' % (f, r))

        print()
        print('  ── 显式 type=3（应一律不吸附）──')
        for f in (0, 1, 30):
            r = tab.ev(CALL % (parts, '3', f, f, 'touch_drag28'))
            print('    from=%-8s → %s' % (f, r))

        print()
        print('  ── 吸附账本（应只有缺省 type 的记录）──')
        print('   ', str(tab.ev('JSON.stringify((window.__l2PartSnap||function(){return []})())'))[:400])
    finally:
        tab.close()


if __name__ == '__main__':
    main()
