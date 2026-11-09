#!/usr/bin/env python3
"""S840 决定性定位：为什么 `__l2play` 触发时 put=0，而手动 `__l2ListenerApply` 却 ret:true。

## 已确证的三件事
```
① 静态：8 行 Type-A 的 action ∈ moc3 全部成立
② 运行时 `__MOC3_PARAMS` 可用（264 模型 / 本模型 466 参数 / 含 touch_drag8）
③ 手动 `__l2ListenerApply(1,{actionName:'touch_idle1'})` ⇒ **ret:true**，但 before=after=0
```
⇒ **手动调用能进到 put，`__l2play` 路径却 put=0** ⇒ 差异在**调用点**，不在函数内部。

## 唯一候选（两个调用点参数不同）
```
play() 里（S814）：  _listenerApplyFor(1, {actionName: String(g), idle:_idleVariantNo(g), draw:'', param:null})
                       其中 g = **本次 play 的组名**
手动测试：            {actionName: 'touch_idle1'}
                       其中 change 里要匹配的也是 'touch_idle1'
```
⇒ 若评测里我 `play(TRIG)` 的 TRIG 与 change 里的名字**规范不一致**（下划线/大小写），
  `cands.find(c => nm.indexOf(c)>=0)` 就失败 ⇒ 不进入写入分支 ⇒ put=0。

## 判据（直接打印决策链，不猜）
对同一模型，分别用 change 里的**原名**和 play 传入的名字调 `__l2ListenerApply`，
比较 ret 与 errLog；再用 `__l2play` 触发后立即读 `__l2ListenerApplied` 计数器增量。

用法：py -3 scripts/diag/diag_s840_listener_decision.py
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

JS_TRY = r"""(()=>{try{
  const nm='%s';
  const before=window.__l2ListenerApplied||0;
  const r=window.__l2ListenerApply? window.__l2ListenerApply(1,{actionName:nm,idle:null,draw:'',param:null}) : 'NO_ENTRY';
  const after=window.__l2ListenerApplied||0;
  return JSON.stringify({name:nm, ret:r, delta:after-before, total:after});
}catch(e){return 'EXC '+e}})()"""

JS_PLAYCNT = r"""(()=>{try{
  const g='%s';
  const before=window.__l2ListenerApplied||0;
  const pr=window.__l2play? !!window.__l2play(g) : 'NO_ENTRY';
  const st=window.__l2StateData?window.__l2StateData():null;
  return JSON.stringify({group:g, play:pr, before:before,
    cur:String((st&&st.actionName)||'')});
}catch(e){return 'EXC '+e}})()"""

JS_CNT = r"""(()=>{try{
  return JSON.stringify({total:window.__l2ListenerApplied||0,
    errs:(window.__l2ErrLog&&Array.isArray(window.__l2ErrLog))?window.__l2ErrLog.slice(-5):null});
}catch(e){return 'EXC '+e}})()"""


def main():
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url = BASE + '?ship=' + MODEL
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='s840')
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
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
        print('fps', round(pg.require_frames(seconds=1.5), 1))
        time.sleep(2.0)

        print('\n' + '=' * 90)
        print('① 直接用 change 里的名字逐个调 __l2ListenerApply（看哪个能写）')
        print('=' * 90)
        for nm in ['touch_idle1', 'touch_idle3', 'touch_idle8', 'touch_idle9',
                   'touchidle1', 'TouchIdle1']:
            r = pg.ev(JS_TRY % nm)
            print('  %-14r -> %s' % (nm, str(r)[:150]))

        print('\n' + '=' * 90)
        print('② 用 __l2play 触发，看 __l2ListenerApplied 计数器是否增长')
        print('=' * 90)
        pg.ev("(()=>{try{return window.__l2play?window.__l2play('idle'):0}catch(e){return 0}})()")
        time.sleep(1.5)
        for g in ['touch_idle1', 'touch_idle8']:
            r = pg.ev(JS_PLAYCNT % g)
            print('  play(%r) -> %s' % (g, str(r)[:160]))
            time.sleep(2.5)
            c = pg.ev(JS_CNT)
            print('     2.5s 后计数: %s' % str(c)[:220])
            pg.ev("(()=>{try{return window.__l2play?window.__l2play('idle'):0}catch(e){return 0}})()")
            time.sleep(1.5)

        print('\n' + '=' * 90)
        print('判定')
        print('  ① 若「touch_idle1」名 delta>0 而「touchidle1」=0 ⇒ norm 匹配正常，问题不在这层')
        print('  ② 若 play(touch_idle1) 后计数不增 ⇒ play() 里没调到 _listenerApplyFor')
        print('     ⇒ 查 play() 是否真的执行到 S814 那段（可能提前 return / 异常）')
        print('  ③ 若计数增但 put=0 ⇒ 写入分支内部还有门（如 _delayGate / 值未变跳过）')
        print('=' * 90)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
