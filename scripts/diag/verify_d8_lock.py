"""实测判定区8 连续点击时 _trigLock 与 group 的真实序列。

## 为什么不能先等布局
静态分析结论：
  L12877 `_coolMark(name, am.limit_time)` 每次点击置 `_trigLock[k]=true`
  L6686  `_coolBlocked` 解构但 **0 调用点** ⇒ 锁不拦截
  L65    `_coolRelease` **0 调用点** ⇒ 锁不释放
  ⇒ 理论上「不拦」= 可以重播，与用户报告矛盾 ⇒ 必须实测

## 本脚本
用 `__l2CoolDbg()` 读锁表，配合 group 序列。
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

STATE = r"""(function(){
  var o={};
  try{ o.cool = window.__l2CoolDbg?window.__l2CoolDbg():null; }catch(e){ o.coolErr=String(e).slice(0,60); }
  try{
    var m=window.__l2ModelRef();
    var mm=m.internalModel.motionManager;
    o.group=String((mm.state||{}).currentGroup||'');
  }catch(e){}
  try{
    var cm=window.__l2ModelRef().internalModel.coreModel;
    ['Param162','Param163','Param164','touch_drag8'].forEach(function(p){
      var i=cm.getParameterIndex(p);
      o[p]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;
    });
  }catch(e){}
  return JSON.stringify(o);
})()"""

# 直接调 play('touch_drag8') 观察重播（绕过几何问题）
PLAY8 = r"""(function(){
  window.__pg8=window.__pg8||[];
  try{
    var m=window.__l2ModelRef();
    var mm=m.internalModel.motionManager;
    var r=window.__l2play?window.__l2play('touch_drag8'):null;
    window.__pg8.push({t:Math.round(performance.now()), ret:String(r),
                       g:String((mm.state||{}).currentGroup||'')});
    return JSON.stringify({ret:String(r), g:String((mm.state||{}).currentGroup||'')});
  }catch(e){ return JSON.stringify({err:String(e).slice(0,80)}); }
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8lock')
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

    print('=== 初始 ===')
    print(' STATE:', pg.ev(STATE))

    print('\n=== 连续播 touch_drag8 五次（间隔 1.2s，动作时长约 4.8s）===')
    for i in range(1, 6):
        r = pg.ev(PLAY8)
        st = pg.ev(STATE)
        print(f'\n第 {i} 次: {r}')
        if isinstance(st, str):
            try:
                st = json.loads(st)
            except Exception:
                st = {}
        print('  group=%s  lock=%s  coolUntil=%s'
              % (st.get('group'),
                 (st.get('cool') or {}).get('lock'),
                 (st.get('cool') or {}).get('until')))
        print('  参数:', {k: st.get(k) for k in ('Param162', 'Param163', 'Param164', 'touch_drag8')})
        time.sleep(1.2)

    # 再看一次播放记录
    print('\n=== play 调用记录 ===')
    print(pg.ev('(function(){return JSON.stringify(window.__pg8||[]);})()'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass