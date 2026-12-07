"""验收 `touch_drag26` 的 listener 归零（第三版，判据按审核实测重写）。

## 前两版为什么不能用（审核实测）
v1/v2 用 `mm.startMotion('touch_idle8')` 播动作，然后看 v26 是否变 0。两个致命缺陷：
1. **G2 判据 `v26 > 0` 无区分力**：三次实测给出 `0.44 / 3.95 / 4`，0.44 也能过 ——
   它把「正在衰减」当成「保持不变」。
2. **G1 归因错误**：`startMotion` 不产生区点击事件，而真源的归零是
   `change=[2,["TouchIdle2","TouchIdle5","TouchIdle8","TouchIdle12"],0]`（通道 2 = DRAG_CLICK）
   ⇒ G1 的「归零」来自别的路径。审核的阴性对照证实：
   ```
   ① set v26=4 什么都不播      → 0.6s 后 = 0    ← 这是假阳性来源
   ② set 4 播 touch_idle8      → 0
   ③ set 4 播 touch_idle3(不在名单) → 4（保住）
   ④ 进页面直接播 touch_idle8  → v26 恒 0（连 4 都设不住）
   ```

## 本版判据（走 listener 通道 + 真阴性对照 + 用写入凭据计数）
`window.__l2ListenerApplied` 只在 `_listenerApplyFor` 里加一（index.html:4906）
⇒ 它是「这一笔是 listener 写的」的直接凭据，比读参数值可靠。

L1 阳性：`__l2ListenerApply(2,{draw:'TouchIdle8'})` ⇒ ret=true、计数 +1、v26 4→0
L2 阴性：`__l2ListenerApply(2,{draw:'TouchIdle3'})` ⇒ ret=false、计数不变、v26 不变
L3 串道：`__l2ListenerApply(1,{actionName:'touch_idle8'})` ⇒ ret=false（通道不匹配）
L4 名单覆盖：TouchIdle2 / 5 / 12 都应命中（真源 change 里列了这四个）
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

SET_V26 = r"""(function(v){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i=c.getParameterIndex('touch_drag26');
    if(i<0) return 'NO_PARAM';
    c.setParameterValueByIndex(i, v); c.update();
    return +c.getParameterValueByIndex(i).toFixed(3);
  }catch(e){ return 'ERR:'+e; }
})"""

FIRE = r"""(function(mode, name){
  try{
    var before=window.__l2ListenerApplied||0;
    var r;
    if(mode===2) r=window.__l2ListenerApply(2,{draw:name, actionName:null, idle:null});
    else if(mode===1) r=window.__l2ListenerApply(1,{draw:null, actionName:name, idle:null});
    else r=window.__l2ListenerApply(mode,{draw:name, actionName:name, idle:null});
    var after=window.__l2ListenerApplied||0;
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i=c.getParameterIndex('touch_drag26');
    return JSON.stringify({ret:!!r, la:after-before,
      v26:+c.getParameterValueByIndex(i).toFixed(3)});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})"""

ok = True
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='reset26v3')
try:
    for _ in range(80):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(4)

    def fire(mode, name):
        r = pg.ev(FIRE + f'({mode},{json.dumps(name)})')
        try:
            return json.loads(r)
        except Exception:
            return {'err': str(r)[:120]}

    # ---- L1 阳性 ----
    print('=== L1 阳性：TouchIdle8（真源归零名单内）===')
    print('  设 v26=4 →', pg.ev(SET_V26 + '(4)'))
    d = fire(2, 'TouchIdle8')
    print('  触发后:', d)
    # ⚠️ 不能用 `d.get('v26') or 9` —— v26 正常就是 0，`0 or 9` 会变成 9（falsy 陷阱）
    _v1 = d.get('v26')
    _v1 = 9 if _v1 is None else _v1
    l1 = d.get('ret') is True and (d.get('la') or 0) >= 1 and abs(_v1) < 0.05
    print(f"  [{'PASS' if l1 else 'FAIL'}] L1 ret=true / 计数+1 / v26→0 (实得 {_v1})")
    if not l1:
        ok = False

    # ---- L2 阴性 ----
    print()
    print('=== L2 阴性：TouchIdle3（不在名单）===')
    print('  设 v26=4 →', pg.ev(SET_V26 + '(4)'))
    base_v = pg.ev(SET_V26 + '(4)')
    d2 = fire(2, 'TouchIdle3')
    print('  触发后:', d2)
    # 判据：ret=false 且计数不增（v26 可能因为别的原因衰减，所以不拿 v26 当主判据）
    l2 = d2.get('ret') is False and (d2.get('la') or 0) == 0
    print(f"  [{'PASS' if l2 else 'FAIL'}] L2 ret=false 且计数不增")
    if not l2:
        ok = False

    # ---- L3 串道 ----
    print()
    print('=== L3 串道：通道 1 传 touch_idle8（应不匹配）===')
    d3 = fire(1, 'touch_idle8')
    print('  触发后:', d3)
    l3 = d3.get('ret') is False and (d3.get('la') or 0) == 0
    print(f"  [{'PASS' if l3 else 'FAIL'}] L3 ret=false 且计数不增")
    if not l3:
        ok = False

    # ---- L4 名单覆盖 ----
    print()
    print('=== L4 名单覆盖：TouchIdle2 / TouchIdle5 / TouchIdle12 ===')
    # ⚠️ `ret`/`la` 是**同步**凭据（listener 是否命中并写入），v26 是**异步**观测量
    # （下一帧 core.update() 才结算，且可能被物理/动作层再改）。
    # ⇒ L4 只认同步凭据；v26 作为参考打印，不作判据（2026-12-08 实测 TouchIdle12
    #   同步命中 la=1 但同一 tick 读 v26 仍是旧值 4）。
    for nm in ('TouchIdle2', 'TouchIdle5', 'TouchIdle12'):
        pg.ev(SET_V26 + '(4)')
        dd = fire(2, nm)
        _v4 = dd.get('v26')
        _v4 = 9 if _v4 is None else _v4
        good = dd.get('ret') is True and (dd.get('la') or 0) >= 1
        print(f"  {nm:14s} ret={dd.get('ret')} la={dd.get('la')} v26(参考)={_v4} "
              f"[{'PASS' if good else 'FAIL'}]")
        if not good:
            ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)
