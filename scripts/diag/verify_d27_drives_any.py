"""最终定论：d27=0..6 时，全部 drawable 里有没有任何 vis/op 变化。

这是判断「d27 是否驱动画面」的唯一可靠方法（不是只看 5 个候选格）。
"""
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

# 冻结动作后扫全量 drawable
FREEZE = r"""(function(){
  try{ var mm=window.__l2ModelRef().internalModel.motionManager;
       mm.stopAllMotions&&mm.stopAllMotions(); }catch(e){}
  return 'FROZEN';})()"""

SNAP = r"""(function(){
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var n=cm.getDrawableCount?cm.getDrawableCount():0;
  var o={n:n, sig:[]};
  for(var i=0;i<n;i++){
    var v=0, p=0;
    try{ v=cm.getDrawableDynamicFlagIsVisible(i)?1:0; }catch(e){}
    try{ p=Math.round(cm.getDrawableOpacity(i)*1000); }catch(e){}
    o.sig.push(v*100000+p);
  }
  return JSON.stringify(o);})()"""

SET27 = r"""(function(v){
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  if(i<0) return 'NO';
  cm._parameterValues[i]=v;
  try{ cm.update(); }catch(e){}
  return 'OK';
})(__V__)"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='fullscan')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    pg.ev(FREEZE)
    time.sleep(1.5)
    print('冻结:', pg.ev(FREEZE))

    base = None
    diffs = {}
    for v in range(0, 7):
        pg.ev(SET27.replace('__V__', str(v)))
        time.sleep(0.8)
        s = pg.ev(SNAP)
        if isinstance(s, str):
            try:
                s = json.loads(s)
            except Exception:
                continue
        sig = s.get('sig') or []
        if base is None:
            base = sig
            print(f'd27={v}: 基线 {len(sig)} 个 drawable')
            continue
        changed = [i for i in range(min(len(base), len(sig))) if base[i] != sig[i]]
        diffs[v] = len(changed)
        print(f'd27={v}: 与基线不同的 drawable = {len(changed)} 个' +
              (f'  idx={changed[:12]}' if changed else ''))
    print()
    total = sum(diffs.values())
    print('结论:', '✅ d27 驱动画面（有变化）' if total else
          '❌ d27 不驱动任何 drawable（画面与 d27 无关）')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass