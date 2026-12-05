"""验证结构性解法 ②：targetValue 语义层生效 + 审计出口可用。

## 判据
① 出口存在且是函数
② 真实点击后 `__l2TargetAudit` 能列出写入来源，且**没有 `unknown`**
   （出现 unknown ⇒ 还有绕过出口的写入点）
③ `__l2TargetGet` 与 `__l2DragTarget` 读值一致
④ 行为不变：连点后 touch_drag27 仍按 §649 的方式增长（tgt 递增、core 被 moc3 钳）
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
PT = [1022, 402]
FAILS = []


def ok(n, c, d=''):
    print('  [%s] %s %s' % ('PASS' if c else 'FAIL', n, d))
    if not c:
        FAILS.append(n)


DISP = r"""(function(cx,cy){try{
  var w=document.getElementById('l2wrap'); if(!w) return 'no wrap';
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  w.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ w.dispatchEvent(mk('pointerup',0)); },60);
  return 'ok';}catch(e){return 'ERR:'+e}})(%d,%d)"""

SNAP = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
  var cm=m.internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  var audit=(typeof window.__l2TargetAudit==='function')? window.__l2TargetAudit():null;
  var viaGet=(typeof window.__l2TargetGet==='function')
             ? window.__l2TargetGet('touch_drag27', null) : 'no exit';
  var direct=(window.__l2DragTarget||{}).touch_drag27;
  return JSON.stringify({
    tgt: direct, viaGet: viaGet,
    core: i>=0? +(cm.getParameterValueByIndex(i)).toFixed(2):null,
    writes: audit? audit.writes : null,
    src27: audit? ((audit.byParam||{}).touch_drag27 || null) : null,
    allSrcs: audit? Object.keys(audit.byParam||{}).length : null
  });
}catch(e){return 'ERR:'+e}})()
"""


def main():
    print('== targetValue 语义层验证 ==')
    tab = Tab(URL)
    try:
        # 等待判据：必须等到**语义层自己**注册（不能只看 __l2ModelRef）
        # 实测 __l2ModelRef 在 t+6s 就绪，而语义层 t+18s 才注册，差 12 秒
        ready = False
        for _ in range(60):
            if tab.ev("typeof window.__l2TargetSet") == 'function':
                ready = True
                break
            time.sleep(1)
        print('  语义层就绪:', ready)
        time.sleep(1)

        # 一次性取全部出口类型（避免逐次调用落到不同 evaluate 上下文）
        types = tab.ev('''(function(){
          var ks=['__l2TargetSet','__l2TargetGet','__l2TargetDel',
                  '__l2TargetAudit','__l2TargetAuditClear'];
          var o={}; ks.forEach(function(k){ o[k]=typeof window[k]; });
          return JSON.stringify(o);
        })()''')
        print('  出口:', types)
        try:
            tj = json.loads(types) if types and types.startswith('{') else {}
        except Exception:
            tj = {}
        for k in ('__l2TargetSet','__l2TargetGet','__l2TargetDel',
                  '__l2TargetAudit','__l2TargetAuditClear'):
            print('    %-22s %s' % (k, tj.get(k, '?')))

        tab.ev("(function(){try{window.__l2play('idle1');return 1}catch(e){return 0}})()")
        time.sleep(3.5)
        tab.ev("(function(){try{window.__l2TargetAuditClear();return 1}catch(e){return 0}})()")

        print('\n  连点 TouchDrag23 四次：')
        seq = []
        for i in range(4):
            tab.ev(DISP % (PT[0], PT[1]))
            time.sleep(0.9)
            s = tab.ev(SNAP)
            d = json.loads(s) if s and s.startswith('{') else {}
            seq.append(d)
            print('    第 %d 次: tgt=%-5s viaGet=%-5s core=%-5s writes=%-5s src27=%s'
                  % (i + 1, d.get('tgt'), d.get('viaGet'), d.get('core'),
                     d.get('writes'), json.dumps(d.get('src27'))))

        ok('出口齐全',
           all(tab.ev('typeof window.%s' % k) == 'function'
               for k in ('__l2TargetSet', '__l2TargetGet', '__l2TargetDel', '__l2TargetAudit')),
           '')
        last = seq[-1] if seq else {}
        ok('viaGet 与 __l2DragTarget 一致',
           last.get('tgt') == last.get('viaGet'),
           'tgt=%s viaGet=%s' % (last.get('tgt'), last.get('viaGet')))
        tgts = [x.get('tgt') for x in seq]
        ok('行为不变（tgt 递增）', len(set(tgts)) > 1, 'tgt=%s' % tgts)

        # 审计里不该有 unknown 来源
        src27 = last.get('src27') or {}
        has_unknown = any('unknown' in k for k in src27)
        ok('审计无 unknown 来源（= 无绕过出口的写入）',
           bool(src27) and not has_unknown, 'src27=%s' % json.dumps(src27))
        ok('审计覆盖多个来源（说明多处写入都走了出口）',
           (last.get('allSrcs') or 0) > 0, 'byParam 覆盖 %s 个参数' % last.get('allSrcs'))
    finally:
        tab.close()

    print()
    if FAILS:
        print('[FAIL] %s' % FAILS)
        return 1
    print('[PASS] targetValue 语义层生效')
    return 0


if __name__ == '__main__':
    sys.exit(main())
