"""找出符纸三区（TouchDrag6/7/8）在哪个待机组下才有几何。

## 背景
用户：「游戏里符纸播完后连续点同一处第四次重新播动作8」
但 idle1 下这三个区 `SCREENOF → NULL`（无几何）。

## 真源数据
```
touch_drag6 曲线末值: Param163=1.0
touch_drag7 曲线末值: Param162=1.0, Param163=1.0
touch_drag8 曲线末值: Param162=1.0, Param163=1.0, Param164=1.0
其余动作全 0
```
⇒ 三个动作曲线末值递增 = 「逐层累加」的真源实现

## 本脚本
遍历常见待机组（idle1/idle2/.../idle21/touch_idle*），看哪个组下这三个区有几何。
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
       'for(var i=0;i<tl.children.length;i++){var c=tl.children[i];'
       'if(c.dataset&&c.dataset.k==="live2d"){'
       'if(!c.classList.contains("on"))c.click();return "OK";}}return "NO";})()')

PROBE = ('(function(){var f=window.__L2_SCREENOF;if(typeof f!=="function")return false;'
         'var ns=["TouchDrag23","TouchDrag25","TouchHead","TouchBody"];'
         'for(var i=0;i<ns.length;i++){try{var s=f(ns[i]);if(s&&s.cx!==undefined)return true;}'
         'catch(e){}}return false;})()')

CHECK = r"""(function(gs){
  var out={};
  var f=window.__L2_SCREENOF;
  for(var i=0;i<gs.length;i++){
    var g=gs[i];
    try{ window.__l2play(g); }catch(e){}
    /* 等一帧让几何刷新 */
    var s=null;
    try{ s=f('TouchDrag6'); }catch(e){}
    var s7=null; try{ s7=f('TouchDrag7'); }catch(e){}
    var s8=null; try{ s8=f('TouchDrag8'); }catch(e){}
    out[g]={
      d6:(s&&s.cx!==undefined)?[s.cx,s.cy,s.n]:null,
      d7:(s7&&s7.cx!==undefined)?[s7.cx,s7.cy,s7.n]:null,
      d8:(s8&&s8.cx!==undefined)?[s8.cx,s8.cy,s8.n]:null
    };
  }
  return JSON.stringify(out);
})(__GS__)"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='find6')
try:
    time.sleep(20)
    pg.ev(CUT)
    time.sleep(12)
    for _ in range(80):
        if pg.ev(PROBE) is True:
            break
        time.sleep(0.5)

    # 先看有哪些组
    groups = pg.ev('''(function(){
      try{ var m=window.__l2ModelRef();
        var d=m.internalModel.motionManager.definitions;
        return JSON.stringify(Object.keys(d||{}));
      }catch(e){ return '[]'; }
    })()''')
    if isinstance(groups, str):
        try:
            groups = json.loads(groups)
        except Exception:
            groups = []
    print('可用组数:', len(groups))
    cand = [g for g in groups if g.startswith('idle') or g.startswith('touch_idle')]
    print('候选组:', len(cand))

    # 逐个试（每个只等 0.8s，快速筛）
    found = []
    for g in cand:
        r = pg.ev(f"""(function(){{
          try{{ window.__l2play('{g}'); }}catch(e){{}}
          return 1;
        }})()""")
        time.sleep(0.9)
        hit = pg.ev(r"""(function(){
          var f=window.__L2_SCREENOF;
          var o={g:(window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup};
          ['TouchDrag6','TouchDrag7','TouchDrag8'].forEach(function(n){
            try{ var s=f(n); o[n]=s&&s.cx!==undefined?[s.cx,s.cy,s.n]:null; }catch(e){ o[n]=null; }
          });
          return JSON.stringify(o);
        })()""")
        if isinstance(hit, str):
            try:
                hit = json.loads(hit)
            except Exception:
                continue
        if hit.get('TouchDrag6') or hit.get('TouchDrag7') or hit.get('TouchDrag8'):
            found.append(hit)
            print('  ✅', json.dumps(hit, ensure_ascii=False))

    print()
    print('=== 找到 %d 个组有符纸几何 ===' % len(found))
    for f in found:
        print(' ', json.dumps(f, ensure_ascii=False))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass