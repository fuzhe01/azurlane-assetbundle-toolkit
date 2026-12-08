"""查 ensureStateToggles 是否把 TouchDrag25 并进 STATE_TOGGLES。"""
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

DIAG = r"""(function(){
  var o={};
  /* ① ensureStateToggles 是否暴露 */
  o.hasEnsure=typeof window.ensureStateToggles;
  /* ② __stateTogglesInfo 看基础层条目 */
  try{
    var f=window.__stateTogglesInfo;
    if(typeof f==='function'){
      var info=f();
      o.info=JSON.stringify(info).slice(0,300);
    }
  }catch(e){ o.e1=String(e).slice(0,80); }
  /* ③ 强制跑一次 ensureStateToggles 再看 */
  try{
    if(typeof window.ensureStateToggles==='function'){
      var p=window.ensureStateToggles();
      o.ret=String(p);
      if(p && typeof p.then==='function'){
        p.then(function(st){
          try{
            var arr=st['feiteliekaer_4']||[];
            o.after=arr.map(function(x){
              return {trig:x.trigger, param:x.param, kind:x.kind};
            }).slice(0,20);
          }catch(e){ o.afterErr=String(e).slice(0,80); }
        });
        return JSON.stringify({async:true, hasEnsure:o.hasEnsure});
      }
      var arr2=p['feiteliekaer_4']||[];
      o.after=arr2.map(function(x){return {trig:x.trigger, param:x.param};}).slice(0,20);
    }
  }catch(e){ o.e2=String(e).slice(0,120); }
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='ensurest')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('第一次:', pg.ev(DIAG))
    time.sleep(3)
    # 再查一次（异步完成后再看）
    r = pg.ev(r"""(function(){
      try{
        var f=window.__stateTogglesInfo;
        if(typeof f!=='function') return 'NO_INFO';
        var info=f();
        return JSON.stringify(info).slice(0,400);
      }catch(e){ return 'ERR:'+e; }
    })()""")
    print('\nstateTogglesInfo:', r)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass