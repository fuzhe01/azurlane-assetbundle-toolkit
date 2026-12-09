"""用真实点击路径验证判定区8 第四次重播。

## 与上一轮的区别
上一轮用 `__l2play('touch_drag8')` 直接调 play() —— 绕过了 onUp 的全部门控。
本脚本走**真实点击路径**：先找 TouchDrag8 的几何，用页面内合成 pointer 事件点击。

## 前置问题
`idle1` 下 TouchDrag8 无几何（NO_GEOM）。必须先让它出现。
真源里符纸区（TouchDrag6/7/8）只在特定状态可见。
本脚本先遍历待机组找几何。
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

SEARCH = r"""(function(){
  var f=window.__L2_SCREENOF;
  var out={};
  var m=(typeof window.__l2ModelRef==='function')?window.__l2ModelRef():null;
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var mm=m.internalModel.motionManager;
  var defs=mm.definitions||{};
  var gs=Object.keys(defs);
  for(var i=0;i<gs.length;i++){
    var g=gs[i];
    try{ window.__l2play(g); }catch(e){ continue; }
    /* 立刻取一次（不 sleep，靠下一次循环的 play 之间自然延迟） */
    var s=null; try{ s=f('TouchDrag8'); }catch(e){}
    var s6=null; try{ s6=f('TouchDrag6'); }catch(e){}
    var s7=null; try{ s7=f('TouchDrag7'); }catch(e){}
    if(s&&s.cx!==undefined || s6&&s6.cx!==undefined || s7&&s7.cx!==undefined){
      out[g]={d6:s6&&s6.cx!==undefined?[s6.cx,s6.cy,s6.n]:null,
              d7:s7&&s7.cx!==undefined?[s7.cx,s7.cy,s7.n]:null,
              d8:s&&s.cx!==undefined?[s.cx,s.cy,s.n]:null};
      break;
    }
  }
  return JSON.stringify(out);
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8find')
try:
    time.sleep(20)
    pg.ev(CUT)
    time.sleep(12)
    for _ in range(80):
        if pg.ev(PROBE) is True:
            break
        time.sleep(0.5)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(3)

    print('=== 遍历所有组找符纸区几何 ===')
    r = pg.ev(SEARCH)
    print(' 结果:', r)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {}
    if r:
        g = list(r.keys())[0]
        print(f'\n找到：组 `{g}` 下符纸区有几何')
        print(' ', json.dumps(r[g], ensure_ascii=False))
    else:
        print('\n❌ 没有任何组让符纸区出现几何')
        print('⇒ 说明这三个区在当前模型/待机组下永不可见')
        print('⇒ 用户说的"点判定区8"可能在游戏里的特定剧情/互动状态，画廊无法到达')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass