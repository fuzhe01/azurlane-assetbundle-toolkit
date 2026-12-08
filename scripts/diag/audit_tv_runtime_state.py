"""运行时实测补全（C 阶段）：验证 feiteliekaer_4 三个 bug 的运行时状态。

## 测什么
1. d27 点击后逻辑值 vs core 值能否涨到 4/5
2. 符纸 Param163/162/164 在 touch_drag6/7/8 后的值
3. touch_idle23 点击后 currentGroup 变化
"""
import io
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

STATE = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  var g=(function(n){try{return cm?cm.getParameterValueById(n):null;}catch(e){return 'ERR';}});
  var mm=r&&r.internalModel&&r.internalModel.motionManager;
  return JSON.stringify({
    d26:g('touch_drag26'), d27:g('touch_drag27'),
    d23:g('touch_drag23'), d24:g('touch_drag24'),
    p163:g('Param163'), p162:g('Param162'), p164:g('Param164'),
    group:mm?mm.state.currentGroup:null,
    dragTarget:(function(){var t=window.__l2DragTarget||{};return {d27:t.touch_drag27,d26:t.touch_drag26};})()
  });})()"""

def click(name):
    # 直接拼 JS 字面量，避免模板替换遗漏
    expr = '(function(){try{window.__l2ListenerApply(2,{draw:' + json.dumps(name) + '});return "OK";}catch(e){return "ERR:"+e;}})()'
    return pg.ev(expr)

SETD = r"""(function(v){
  try{ window.__l2SetDragTarget('touch_drag27',v); return 'OK'; }
  catch(e){ return 'ERR:'+e; }})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='rt')
try:
    time.sleep(12)
    r = pg.ev(CUT)
    print('切 live2d:', r)
    time.sleep(10)

    def st():
        x = pg.ev(STATE)
        if isinstance(x, str):
            try:
                return json.loads(x)
            except Exception:
                return {'raw': x}
        return x

    print('初始:', st())

    # 测 d27 点击累加（走 listener）
    print('\n=== d27 右切累加（TouchDrag23）===')
    for i in range(6):
        click('TouchDrag23')
        time.sleep(1.2)
        s = st()
        print(f'  第{i+1}次: d27(core)={s.get("d27")} d27(target)={s.get("dragTarget",{}).get("d27")} '
              f'd26={s.get("d26")} group={s.get("group")}')

    # 测符纸
    print('\n=== 符纸 touch_drag6/7/8 ===')
    pg.ev("(function(){var s=document.getElementById('l2Motion');if(s){s.value='idle21';s.onchange&&s.onchange();}return 1;})()")
    time.sleep(4)
    print('  idle21 起:', st())
    for name in ('TouchDrag6', 'TouchDrag7', 'TouchDrag8'):
        click(name)
        time.sleep(2)
        s = st()
        print(f'  点 {name}: p163={s.get("p163")} p162={s.get("p162")} p164={s.get("p164")} group={s.get("group")}')
    time.sleep(12)
    print('  等回落:', st())

    # 测 touch_idle23
    print('\n=== TouchIdle23 点击 ===')
    before = st()
    click('TouchIdle23')
    time.sleep(2)
    after = st()
    print(f'  before group={before.get("group")}  after group={after.get("group")}')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass