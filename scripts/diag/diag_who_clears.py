"""定位真正清掉 Param68 的机制。

## 已排除
· `_l2PidsOf` 已含 Param68（281 个参数），`__l2WdvExempt=282` ⇒
  `_writeDefaults` 的豁免**已生效**，不是它清的。

## 剩余嫌疑
A. `saveParameters` / `loadParameters`（Cubism 的存档机制，每帧被调）
B. 当前播放动作的 motion3 曲线里**有** Param68 的曲线 ⇒ 曲线把值推回
C. `_ensureSaveParamsHook` 的恢复逻辑
D. 物理演算（PhysicsSettings 里 Param68 是输出端）

## 判据
1. 停掉所有动作（stopAllMotions）后再写 Param68，看是否保留
2. 若停动作后保留 ⇒ 是 motion 曲线（B），不是复位逻辑
3. 若停动作后仍被清 ⇒ 是 save/load 或物理（A/C/D）
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='diagclear')
try:
    time.sleep(10)
    for _ in range(40):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
              if(c.classList.contains('on')) return 'ALREADY';
              c.click(); return 'OK';
            }
          } return 'NO_TAB';})()""")
        if str(r).strip().strip('"') in ('OK', 'ALREADY', 'NO_TAB'):
            break
        time.sleep(0.5)
    for _ in range(90):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(5)

    def setread(tag, wait=1.2):
        pg.ev("""(function(){
          var c=window.__l2ModelRef().internalModel.coreModel;
          var i=c.getParameterIndex('Param68');
          c.setParameterValueByIndex(i,30); c.update();
          return 1;})()""")
        time.sleep(wait)
        v = pg.ev("(function(){var c=window.__l2ModelRef().internalModel.coreModel;"
                  "var i=c.getParameterIndex('Param68');"
                  "return +c.getParameterValueByIndex(i).toFixed(2);})()")
        print(f'  {tag:38s} Param68 = {v}')
        return float(v)

    print('=== A. 有动作在播时写入（基线）===')
    v_a = setread('playing=true')

    print()
    print('=== B. 停掉所有动作后写入 ===')
    pg.ev("(function(){try{window.__l2ModelRef().internalModel.motionManager.stopAllMotions();}catch(e){}return 1;})()")
    time.sleep(1.5)
    v_b = setread('playing=false（已停动作）')

    print()
    print('=== C. 停动作 + 停物理后写入 ===')
    pg.ev("""(function(){try{
      var im=window.__l2ModelRef().internalModel;
      if(im.physics) im.physics=false;
      return 1;}catch(e){return 0;}})()""")
    time.sleep(0.8)
    v_c = setread('physics=false')

    print()
    print('=== D. 停动作 + 停物理 + 停呼吸/眨眼 ===')
    pg.ev("""(function(){try{
      var im=window.__l2ModelRef().internalModel;
      if(im.eyeBlink) im.eyeBlink=false;
      if(im.breath) im.breath=false;
      return 1;}catch(e){return 0;}})()""")
    time.sleep(0.8)
    v_d = setread('physics+blink+breath=false')

    print()
    print('=== E. 完全冻结 motionManager.update 后写入 ===')
    pg.ev("""(function(){try{
      var mm=window.__l2ModelRef().internalModel.motionManager;
      if(!mm.__origUpd){ mm.__origUpd=mm.update; mm.update=function(){}; }
      return 1;}catch(e){return 0;}})()""")
    time.sleep(0.8)
    v_e = setread('motionManager.update 冻结')

    print()
    print('=' * 62)
    print('结论：')
    if abs(v_b) > 5:
        print(f'  停动作后保留（{v_b}）⇒ 是 **motion 曲线**清的，不是复位逻辑')
    elif abs(v_d) > 5 or abs(v_e) > 5:
        print(f'  停物理/眨眼/呼吸/动作后保留 ⇒ 是物理或自动部件清的')
    else:
        print(f'  全部停掉仍被清（{v_a}/{v_b}/{v_c}/{v_d}/{v_e}）⇒ 是 save/load 或别的每帧逻辑')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass