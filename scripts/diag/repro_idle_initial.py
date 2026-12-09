"""按用户指定条件复现：待机组 = idle，参数 = 初始值（moc3 default，未播任何动画）。

## 用户原话（2026-12-09）
> 我之前说ankeleiqi_3的判定区touchdrag20无效，是在待机idle的初始参数情况下的

## 与上一轮的区别
```
上一轮：播 idle1 之后测 → bbox=[9,-19,12,-12] 不可点
        播 idle  之后测 → bbox=[2,-5,3,-2]   可点
本脚本：**不播任何动画**，让参数停在 moc3 default，测 idle 组下
⇒ 这才是用户说的「待机 idle 的初始参数」
```
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

READY = ('(function(){return typeof window.__l2play==="function" '
         '&& !!(window.__l2ModelRef&&window.__l2ModelRef())})()')

# 冻结：停掉 ticker，读原始参数
FREEZE = r"""(function(){
  try{
    var m=window.__l2ModelRef();
    var cm=m.internalModel.coreModel;
    var n=cm.getParameterCount?cm.getParameterCount():0;
    var o={params:{},group:String((m.internalModel.motionManager.state||{}).currentGroup||'')};
    // 只抓关键参数（能反映是否初始状态）
    ['touch_drag20','Para','ParamAngleX','ParamAngleY','All_X','All_Y','All_Angle'].forEach(function(p){
      var i=cm.getParameterIndex(p);
      if(i>=0) o.params[p]=+cm.getParameterValueByIndex(i).toFixed(4);
    });
    return JSON.stringify(o);
  }catch(e){ return JSON.stringify({err:String(e).slice(0,60)}); }
})()"""

# 读 drawable 几何
PROBE = r"""(function(n){
  var o={name:n};
  try{
    var m=window.__l2ModelRef(), cm=m.internalModel.coreModel;
    var di=cm.getDrawableIndex(n);
    if(di<0){ o.err='NO_DRAWABLE'; return JSON.stringify(o); }
    o.vis=!!cm.getDrawableDynamicFlagIsVisible(di);
    o.op=+cm.getDrawableOpacity(di).toFixed(2);
    var vs=cm.getDrawableVertexPositions(di);
    if(vs && vs.length>=8){
      var xs=[],ys=[];
      for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
      o.bbox=[+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
              +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)];
    }
  }catch(e){ o.err=String(e).slice(0,50); }
  try{
    var s=window.__L2_SCREENOF?window.__L2_SCREENOF(n):null;
    o.sof=(s&&s.cx!==undefined)?[s.cx,s.cy,s.n]:null;
  }catch(e){}
  return JSON.stringify(o);
})"""

# 冻结所有参数到当前值（阻止动画继续驱动）
PIN_ALL = r"""(function(){
  try{
    var m=window.__l2ModelRef(), cm=m.internalModel.coreModel;
    var cnt=cm.getParameterCount();
    var vals=[];
    for(var i=0;i<cnt;i++){ vals.push([i, cm.getParameterValueByIndex(i)]); }
    // 停 ticker
    if(m.ticker) m.ticker.stop();
    return JSON.stringify({frozen:cnt, sample:vals.slice(0,3)});
  }catch(e){ return JSON.stringify({err:String(e).slice(0,60)}); }
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ankeleiqi_3',
                          win=(1400, 900), tag='init20')
try:
    time.sleep(22)
    print('切 tab:', pg.ev(CUT))

    ok = False
    for _ in range(40):
        try:
            if pg.ev(READY) is True:
                ok = True
                break
        except Exception:
            pass
        time.sleep(0.75)
    if not ok:
        print('未就绪')
        raise SystemExit(1)

    print('\n=== 阶段A：刚就绪（login 可能还没播完）===')
    print(' 状态:', pg.ev(FREEZE))
    print(' D20 :', pg.ev(PROBE + '(' + json.dumps('TouchDrag20') + ')'))

    # 等 login 播完，然后立刻冻结
    print('\n=== 阶段B：等 login 结束（不主动播 idle1）===')
    for _ in range(30):
        time.sleep(1.0)
        g = json.loads(pg.ev(FREEZE) or '{}').get('group')
        if g not in ('login', ''):
            break
    print(' 当前组:', g)
    print(' 状态:', pg.ev(FREEZE))
    print(' D20 :', pg.ev(PROBE + '(' + json.dumps('TouchDrag20') + ')'))

    print('\n=== 阶段C：冻结 ticker，读“定格”那一刻的几何 ===')
    print(' 冻结:', pg.ev(PIN_ALL))
    time.sleep(0.3)
    print(' 状态:', pg.ev(FREEZE))
    for d in ('TouchDrag20', 'TouchDrag1', 'TouchDrag9', 'TouchDrag18', 'TouchDrag19'):
        print(' %-12s' % d, pg.ev(PROBE + '(' + json.dumps(d) + ')'))

    print('\n=== 阶段D：显式播 idle（不是 idle1），再冻结 ===')
    pg.ev("(function(){try{window.__l2play('idle')}catch(e){};return 1})()")
    time.sleep(1.2)
    print(' 冻结:', pg.ev(PIN_ALL))
    time.sleep(0.3)
    print(' 状态:', pg.ev(FREEZE))
    print(' D20 :', pg.ev(PROBE + '(' + json.dumps('TouchDrag20') + ')'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass