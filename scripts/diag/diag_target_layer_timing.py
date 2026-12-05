"""诊断：为什么 targetValue 语义层没注册（页面执行到哪一步了）。

## 现象
两次运行结果矛盾：
  第一次：__l2TargetSet=undefined，但 __l2TargetAudit 可用、功能全 PASS
  第二次：5 个出口全 undefined、__l2DragTarget 为空、功能全 FAIL

⇒ 页面执行状态不稳定。要么模型加载慢于探针等待，要么前置代码偶发抛错。

## 本探针
① 长等待（最多 60s），每 2s 采样：模型是否就绪、5 个出口的类型、__l2DragTarget 是否非空
② 抓 __l2ErrLog 与 __l2BootErr
③ 打印「第一次看到各出口为 function」的时刻
"""
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

PROBE = r"""
(function(){
  var ks=['__l2TargetSet','__l2TargetGet','__l2TargetDel',
          '__l2TargetAudit','__l2TargetAuditClear','__l2ModelRef','__l2DragTarget'];
  var o={};
  ks.forEach(function(k){ o[k]=typeof window[k]; });
  o.dragTargetKeys = window.__l2DragTarget ? Object.keys(window.__l2DragTarget).length : -1;
  try{ var m=window.__l2ModelRef&&window.__l2ModelRef(); o.model = m? 'ok':'null'; }
  catch(e){ o.model='ERR'; }
  o.errN = (window.__l2ErrLog||[]).length;
  o.bootErr = window.__l2BootErr ? String(window.__l2BootErr).slice(0,120) : null;
  return JSON.stringify(o);
})()
"""


def main():
    print('== 语义层注册诊断（长等待 + 逐秒采样）==')
    tab = Tab(URL)
    try:
        first_ok = {}
        for i in range(30):
            time.sleep(2)
            r = tab.ev(PROBE)
            try:
                d = json.loads(r or '{}')
            except Exception:
                continue
            tags = []
            for k in ('__l2TargetSet', '__l2TargetGet', '__l2TargetDel',
                      '__l2TargetAudit', '__l2ModelRef'):
                v = d.get(k)
                if v == 'function' and k not in first_ok:
                    first_ok[k] = (i + 1) * 2
                tags.append('%s=%s' % (k.replace('__l2', ''), v))
            print('  t+%-3ds model=%-5s dtKeys=%-3s errN=%-3s  %s'
                  % ((i + 1) * 2, d.get('model'), d.get('dragTargetKeys'),
                     d.get('errN'), ' '.join(tags)))
            if d.get('model') == 'ok' and d.get('__l2TargetSet') == 'function':
                print('\n  ✅ 全部就绪于 t+%ds' % ((i + 1) * 2))
                break

        print()
        print('  首次看到 function 的时刻:')
        for k, v in first_ok.items():
            print('    %-22s t+%ds' % (k, v))
        if '__l2TargetSet' not in first_ok:
            print('    __l2TargetSet 始终未注册 ⇒ 语义层代码未执行')
            r = tab.ev('JSON.stringify((window.__l2ErrLog||[]).slice(-8))')
            print('    errLog 尾部:', str(r)[:700])
            r2 = tab.ev('String(window.__l2BootErr||"")')
            print('    bootErr:', str(r2)[:300])
    finally:
        tab.close()


if __name__ == '__main__':
    main()
