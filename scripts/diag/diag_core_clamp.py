"""验证：Cubism Core 的 setParameterValueById 是否按 moc3 量程钳制。

## 假设
`core.setParameterValueById('touch_drag27', 4)` 但 `getParameterValueByIndex` 读回 3
⇒ Cubism 核心自己钳制到 moc3 range [0,3]
⇒ 我们的 paramExec 写 4，核心存 3

## 判据（纯函数级，不依赖点击）
① 直接 set 4 ⇒ 读回多少
② 用 _parameterValues 数组直写（绕过 setter）⇒ 读回多少
   （Cubism 的参数数组是公开字段 `_parameterValues`，直写可绕过钳制；
     但 resetParameters 等路径可能又钳回去）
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

SHIP = os.environ.get('SHIP', 'feiteliekaer_4')
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP

TEST = r"""
(function(){
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
    var cm=m.internalModel.coreModel;
    var out={};
    var pid='touch_drag27';
    var i=cm.getParameterIndex(pid);
    if(i<0) return JSON.stringify({err:'no param'});
    out.idx=i;
    out.min = cm.getParameterMinimumValue? +cm.getParameterMinimumValue(i).toFixed(2):null;
    out.max = cm.getParameterMaximumValue? +cm.getParameterMaximumValue(i).toFixed(2):null;
    out.def = cm.getParameterDefaultValue? +cm.getParameterDefaultValue(i).toFixed(2):null;

    // ① 通过 setter 写 4
    cm.setParameterValueById(pid, 4);
    out.afterSetter = +cm.getParameterValueByIndex(i).toFixed(2);

    // ② 直写内部数组
    var arr = cm._parameterValues;
    out.hasArr = !!arr;
    if(arr){ arr[i]=4; out.afterArr = +cm.getParameterValueByIndex(i).toFixed(2); }
    // ③ 再调一次 getter 会不会钳回去
    setTimeout(function(){},0);

    // ④ 对照：touch_drag26 (moc3 [0,5]) 写 9
    var j=cm.getParameterIndex('touch_drag26');
    cm.setParameterValueById('touch_drag26', 9);
    out.p26_after9 = +cm.getParameterValueByIndex(j).toFixed(2);
    out.p26_max = cm.getParameterMaximumValue? +cm.getParameterMaximumValue(j).toFixed(2):null;

    return JSON.stringify(out);
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()
"""

AFTER = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); var cm=m.internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  var j=cm.getParameterIndex('touch_drag26');
  return JSON.stringify({
    p27: +cm.getParameterValueByIndex(i).toFixed(2),
    p26: +cm.getParameterValueByIndex(j).toFixed(2)
  });
}catch(e){return 'ERR'}})()
"""


def main():
    print('== Cubism Core 是否钳制参数（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        time.sleep(3)
        r = tab.ev(TEST)
        print('\n  测试结果:')
        try:
            d = json.loads(r or '{}')
        except Exception:
            print('  ', str(r)[:300])
            return
        for k in ('idx', 'min', 'max', 'def', 'afterSetter', 'hasArr',
                  'afterArr', 'p26_after9', 'p26_max', 'err'):
            if k in d:
                print('    %-14s %s' % (k, d[k]))
        time.sleep(0.3)
        print('\n  300ms 后:', tab.ev(AFTER))
    finally:
        tab.close()


if __name__ == '__main__':
    main()
