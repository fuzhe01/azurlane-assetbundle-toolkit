"""关键实验：TouchDrag7/8 的顶点是否由 Param162/164 驱动？

## 用户反馈（2026-12-09）
> 「多次点击判定区8时画面会抖动」
> 「第三个符纸没有在动作8之后保留」
⇒ 用户**能点到**判定区 8，说明它在画布内有位置

## 我之前的实测（diag_d7d8_drawable.py）
```
idle21 下 TouchDrag7 bbox=[-58.2,-526.6,-52.9,-512.1]   y=-526
       TouchDrag8 bbox=[-24.6,-586.1,-19.3,-571.5]      y=-586
⇒ 在画布外（画布 ±10）
```
但那时 Param162/164 都是 0。

## 本实验
强制设 Param162=1 / Param164=1，再看 bbox 是否移动。
若移动 ⇒ 顶点由参数驱动 ⇒ 页面必须正确驱动参数，用户才能点到。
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

# 一次性：设参数 → 等一帧 → 读 bbox
RUN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return 'NO_MODEL';
  var cm=m.internalModel.coreModel;
  window.__drv={log:[]};
  function bbox(nm){
    var di=-1; try{ di=cm.getDrawableIndex(nm); }catch(e){ return null; }
    if(di<0) return null;
    var vs=cm.getDrawableVertexPositions(di);
    if(!vs||vs.length<8) return null;
    var xs=[],ys=[];
    for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
    return [+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
            +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)];
  }
  function setP(n,v){
    try{
      var i=cm.getParameterIndex(n);
      if(i<0) return false;
      /* 绕过 clamp 直写 */
      cm._parameterValues[i]=v;
      if(cm._savedParameters) cm._savedParameters[i]=v;
      return true;
    }catch(e){ return false; }
  }
  function snap(tag){
    window.__drv.log.push({tag:tag,
      t6:bbox('TouchDrag6'), t7:bbox('TouchDrag7'), t8:bbox('TouchDrag8'),
      p162:setP===null?null:+cm.getParameterValueByIndex(cm.getParameterIndex('Param162')).toFixed(2),
      p163:+cm.getParameterValueByIndex(cm.getParameterIndex('Param163')).toFixed(2),
      p164:+cm.getParameterValueByIndex(cm.getParameterIndex('Param164')).toFixed(2)});
  }
  /* 清空所有符纸参数 */
  setP('Param162',0); setP('Param163',0); setP('Param164',0);
  try{ cm.update(); }catch(e){}
  snap('all-0');

  setP('Param162',1);
  try{ cm.update(); }catch(e){}
  snap('p162=1');

  setP('Param163',1);
  try{ cm.update(); }catch(e){}
  snap('p162=1,p163=1');

  setP('Param164',1);
  try{ cm.update(); }catch(e){}
  snap('all-1');

  window.__drv.done=1;
  return 'DONE';
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='driveparam')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle21')}catch(e){};return 1})()")
    time.sleep(2)
    print('执行:', pg.ev(RUN))
    time.sleep(1)
    r = pg.ev("(function(){return JSON.stringify(window.__drv||{})})()")
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {}
    print('\n参数驱动实验:')
    print(f'{"tag":22s} {"TouchDrag6":34s} {"TouchDrag7":34s} TouchDrag8')
    print('-' * 130)
    for it in (r.get('log') or []):
        print(f"  {it.get('tag'):20s} {str(it.get('t6')):34s} "
              f"{str(it.get('t7')):34s} {it.get('t8')}")
    print()
    print('判据：若 p162=1 / p164=1 后 bbox 移到画布内（±10 附近），说明顶点由参数驱动')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass