#!/usr/bin/env python3
"""S838 定位：Type-A 行的 `_listenerApplyFor` 为何 put=0（明明静态可解析）。

## 已知
```
静态核对：8 行 Type-A 的 `action ∈ moc3` 全部成立（已确认）
S837 修了 `param_was_action` 布尔缺陷后，实测 put(目标参数)=**0**
⇒ 执行流在 `put` 之前就 continue 了
```

## 待判死的候选（逐个直接测）
```
C1 `window.__MOC3_PARAMS` 在运行时是 **null**（懒加载未完成 / fetch 失败）
   ⇒ `_ownP` 为 null ⇒ 新判据拿不到 ⇒ tgt 仍为 null ⇒ continue
C2 `ld.type` 与通道号不等（这批行 listener_data.type 可能不是 1）
   ⇒ 外层 `Number(ld.type)===ch` 就不通过
C3 `change` 里的名字与 matchName 不匹配（norm 比较失败）
C4 `execL` 不可用
```

## 判据
直接读 `__l2Moc3Params` 状态 + `__l2ErrLog` 的 listenerNoTarget 记录 + 手动调
`__l2ListenerApply(1,{actionName:'touch_idle1'})` 看返回值与 errLog。

用法：py -3 scripts/diag/diag_s838_why_no_put.py
"""
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_HERE, '..'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'anninvwang_2'
TRIG = 'touch_idle1'
PID = 'touch_drag8'

JS_PROBE = r"""(()=>{try{
  const out={};
  /* C1 moc3 表可用性 */
  try{
    const mp=window.__MOC3_PARAMS;
    out.moc3_null = (mp===null||mp===undefined);
    out.moc3_keys = mp? Object.keys(mp).length : null;
    out.moc3_has_model = !!(mp && mp['MODEL']);
    const s=(mp&&mp['MODEL'])?mp['MODEL']:null;
    out.moc3_size = s? s.size : null;
    out.moc3_has_action = (s&&s.has)? s.has('ACTION') : null;
  }catch(e){ out.moc3_err=String(e); }
  /* 本模型 listener 行的 ld.type */
  const rows=(window.__l2Rows?window.__l2Rows():[])||[];
  const info=[];
  for(const r of rows){
    if(!r||!r.listener_data) continue;
    info.push({id:r.id, param:r.param, action:r.action, pwa:r.param_was_action,
               lt:r.listener_data.type,
               change:JSON.stringify(r.listener_data.change).slice(0,120),
               ssKeys:r.state_sets?Object.keys(r.state_sets).length:0});
  }
  out.rows=info;
  /* C4 execL */
  const pe=window.__l2ParamExecRef?window.__l2ParamExecRef():null;
  out.execL_ok = !!(pe && typeof pe.put==='function');
  out.errLog = window.__l2ErrLog? (Array.isArray(window.__l2ErrLog)?window.__l2ErrLog.slice(-8):Object.keys(window.__l2ErrLog).slice(-8)) : null;
  return JSON.stringify(out);
}catch(e){return 'EXC '+e}})()"""

JS_CALL = r"""(()=>{try{
  const c=window.__l2CoreRef&&window.__l2CoreRef();
  const before=c? +c.getParameterValueById('PID') : null;
  const rix=c? c.getParameterIndex('PID') : null;
  const r=window.__l2ListenerApply? window.__l2ListenerApply(1,{actionName:'TRIG',idle:null,draw:'',param:null}) : 'NO_ENTRY';
  const after=c? +c.getParameterValueById('PID') : null;
  const errs=window.__l2ErrLog? (Array.isArray(window.__l2ErrLog)?window.__l2ErrLog.slice(-6):null) : null;
  return JSON.stringify({ret:r, before:before, after:after, idx:rix, errs:errs});
}catch(e){return 'EXC '+e}})()"""


def main():
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url = BASE + '?ship=' + MODEL
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='s838')
    try:
        ok, secs, last = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
        print('ready', ok, secs)
        if not ok:
            return 2
        for _ in range(160):
            time.sleep(0.7)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                     "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                     "return !!(c&&m&&window.__l2Rows&&window.__l2Rows().length);}"
                     "catch(e){return false}})()") is True:
                break
        pg.detach_frames(fps=60)
        print('fps', pg.require_frames(seconds=1.5))
        time.sleep(2.0)

        js = (JS_PROBE.replace('MODEL', MODEL)
                      .replace('ACTION', 'touch_drag8'))
        raw = pg.ev(js)
        try:
            d = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:
            print('probe raw:', str(raw)[:400]); d = {}

        print('\n' + '=' * 90)
        print('C1  __MOC3_PARAMS 可用性')
        print('=' * 90)
        print('  null?          %s' % d.get('moc3_null'))
        print('  模型数         %s' % d.get('moc3_keys'))
        print('  含本模型?      %s' % d.get('moc3_has_model'))
        print('  参数集大小     %s' % d.get('moc3_size'))
        print('  含 action?     %s' % d.get('moc3_has_action'))

        print('\n' + '=' * 90)
        print('C2  本模型 listener 行（看 ld.type 与 change）')
        print('=' * 90)
        for r in (d.get('rows') or []):
            print('  id=%-11s param=%-12r action=%-12r pwa=%-5s lt=%s'
                  % (r.get('id'), r.get('param'), r.get('action'),
                     r.get('pwa'), r.get('lt')))
            print('     change=%s  ssKeys=%s' % (r.get('change'), r.get('ssKeys')))

        print('\n' + '=' * 90)
        print('C4  execL 可用性: %s' % d.get('execL_ok'))
        print('=' * 90)

        # 手动调一次
        js2 = JS_CALL.replace('PID', PID).replace('TRIG', TRIG)
        raw2 = pg.ev(js2)
        print('\n' + '=' * 90)
        print('手动调 __l2ListenerApply(1,{actionName:%r})' % TRIG)
        print('=' * 90)
        print('  %s' % str(raw2)[:600])

        print('\n' + '=' * 90)
        print('判定')
        print('  C1 moc3_null=True  ⇒ 懒加载没完成，S837 判据拿不到表（修法：不依赖表或提前预热）')
        print('  C2 lt != 1         ⇒ 通道号不对，外层就跳过了（修法：查 listener_data.type 真值）')
        print('  手动 call ret=true ⇒ 目标解析成功；ret=false ⇒ 仍在 continue')
        print('=' * 90)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
