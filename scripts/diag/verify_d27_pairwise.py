"""逐档两两对比，找出 d27 的真实画面档位结构。"""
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

SNAP = r"""(function(){
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var n=cm.getDrawableCount?cm.getDrawableCount():0;
  var sig=[];
  for(var i=0;i<n;i++){
    var v=0,p=0;
    try{ v=cm.getDrawableDynamicFlagIsVisible(i)?1:0; }catch(e){}
    try{ p=Math.round(cm.getDrawableOpacity(i)*100); }catch(e){}
    sig.push(v*100000+p);
  }
  return JSON.stringify(sig);})()"""

SET27 = r"""(function(v){
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  cm._parameterValues[i]=v;
  try{ cm.update(); }catch(e){}
  return 'OK';
})(__V__)"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pairscan')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    try:
        pg.ev("(function(){var mm=window.__l2ModelRef().internalModel.motionManager;mm.stopAllMotions&&mm.stopAllMotions();return 1})()")
    except Exception:
        pass
    time.sleep(1.5)

    snaps = {}
    for v in range(0, 8):
        pg.ev(SET27.replace('__V__', str(v)))
        time.sleep(0.8)
        s = pg.ev(SNAP)
        if isinstance(s, str):
            try:
                snaps[v] = json.loads(s)
            except Exception:
                pass

    print('=== 两两差异（不同 drawable 数）===')
    vs = sorted(snaps)
    print('     ' + ''.join(f'{b:>6d}' for b in vs))
    for a in vs:
        row = []
        for b in vs:
            if a == b:
                row.append('     -')
            else:
                d = sum(1 for i in range(min(len(snaps[a]), len(snaps[b])))
                        if snaps[a][i] != snaps[b][i])
                row.append(f'{d:>6d}')
        print(f'{a:>4d} ' + ''.join(row))

    print()
    print('=== 等价类（差异=0 视为同画面）===')
    groups = []
    used = set()
    for a in vs:
        if a in used:
            continue
        g = [a]
        used.add(a)
        for b in vs:
            if b in used:
                continue
            if snaps[a] == snaps[b]:
                g.append(b)
                used.add(b)
        groups.append(g)
    for g in groups:
        print(f'  画面组: d27 = {g}')
    print(f'\n⇒ 共 {len(groups)} 个不同画面')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass