"""验证 d27 越界后电视画面是否按周期 3 切换（用户要 1-2-3-1-2-3）。

## 判据
电视画面 5 格 = idle8/6/5/3/2_000 的 vis/opacity 组合。
d27=0..5 时逐档读这 5 格的 vis/op，看是否 0/3 同画面、1/4 同画面、2/5 同画面。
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

# 读电视 5 格的 vis/op（按名字模糊匹配）
TV = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  if(!cm) return JSON.stringify({err:'NO_CORE'});
  var i=cm.getParameterIndex('touch_drag27');
  var o={d27: i>=0? +cm.getParameterValueByIndex(i).toFixed(2):null, cells:{}};
  // drawable 列表
  var dc=cm.getDrawableCount?cm.getDrawableCount():0;
  var ids=[];
  for(var k=0;k<dc;k++){ try{ ids.push(cm.getDrawableId(k)); }catch(e){ ids.push(''); } }
  // 电视 5 格：找 idle8/idle6/idle5/idle3/idle2 相关
  var want=/^(idle8|idle6|idle5|idle3|idle2)(_000)?$/i;
  for(var k2=0;k2<ids.length;k2++){
    var nm=String(ids[k2]);
    if(!want.test(nm)) continue;
    var vis=null, op=null;
    try{ vis=cm.getDrawableDynamicFlagIsVisible(k2); }catch(e){}
    try{ op=+cm.getDrawableOpacity(k2).toFixed(3); }catch(e){}
    o.cells[nm]={i:k2, vis:vis, op:op};
  }
  return JSON.stringify(o);})()"""

SET27 = r"""(function(v){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r.internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  if(i<0) return 'NO_PARAM';
  try{ cm._parameterValues[i]=v; }catch(e){ return 'ERR:'+e; }
  return 'OK';
})(__V__)"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='tvcycle')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
    base = pg.ev(TV)
    if isinstance(base, str):
        try:
            base = json.loads(base)
        except Exception:
            pass
    print('电视格:', list((base.get('cells') or {}).keys()))
    print()
    print(f'{"d27":>4s}  电视 5 格 (vis/op)')
    print('-' * 70)
    sigs = {}
    for v in range(0, 7):
        pg.ev(SET27.replace('__V__', str(v)))
        time.sleep(1.5)
        s = pg.ev(TV)
        if isinstance(s, str):
            try:
                s = json.loads(s)
            except Exception:
                continue
        cells = s.get('cells') or {}
        parts = []
        for nm in sorted(cells):
            c = cells[nm]
            parts.append(f'{nm}={c.get("vis")}/{c.get("op")}')
        sig = '|'.join(parts)
        sigs[v] = sig
        print(f'{v:>4d}  {sig[:100]}')
    print()
    print('=== 周期判定（用户要 0/3 同、1/4 同、2/5 同）===')
    for a, b in ((0, 3), (1, 4), (2, 5)):
        same = sigs.get(a) == sigs.get(b)
        print(f'  d27={a} vs d27={b}: {"✅ 同画面" if same else "❌ 不同"}')
    for a, b in ((0, 1), (1, 2), (2, 3)):
        diff = sigs.get(a) != sigs.get(b)
        print(f'  d27={a} vs d27={b}: {"✅ 不同（应不同）" if diff else "❌ 相同（应不同）"}')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass