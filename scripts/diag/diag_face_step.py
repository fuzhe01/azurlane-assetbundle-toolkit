"""精确定位探针里的 NO_PATCH：逐步查 MEASURE 的每个判据。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8'
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='step')
try:
    time.sleep(10)
    for _ in range(30):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
              if(c.classList.contains('on')) return 'A';
              c.click(); return 'OK';
            }
          } return 'NO_TAB';})()""")
        if str(r).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
            break
        time.sleep(0.5)
    time.sleep(4)

    print('=== 逐步检查 MEASURE 的每个前置条件 ===')
    d = pg.ev("""(function(){
      var stage=document.getElementById('imgStage');
      var pt=document.getElementById('facePatch');
      return JSON.stringify({
        hasStage: !!stage,
        hasPt: !!pt,
        ptDisplay: pt ? pt.style.display : null,
        stageTag: stage ? stage.tagName+'.'+stage.className : null,
        childCount: stage ? stage.children.length : -1
      });})()""")
    print(' 1)', d)

    # 点表情1
    r = pg.ev("""(function(){
      var bar=document.getElementById('faceBar');
      if(!bar) return 'NO_BAR';
      var b=bar.querySelector('button[data-f="1"]');
      if(!b) return 'NO_BTN';
      if(b.onclick) b.onclick();
      return 'CLICKED';})()""")
    print(' 2) 点击:', r)

    for i in range(12):
        time.sleep(0.3)
        d2 = pg.ev("""(function(){
          var pt=document.getElementById('facePatch');
          return JSON.stringify({
            display: pt?pt.style.display:null,
            left: pt?pt.style.left:null,
            w: pt?pt.style.width:null,
            src: pt?pt.getAttribute('src'):null,
            complete: pt?pt.complete:null,
            nw: pt?pt.naturalWidth:null
          });})()""")
        if isinstance(d2, str):
            d2 = json.loads(d2)
        print(f" 3.{i}) {d2}")
        if d2.get('display') == 'block' and (d2.get('nw') or 0) > 0:
            break

    print()
    print('=== 完整的 MEASURE ===')
    d3 = pg.ev(r"""(function(){
      try{
        var stage=document.getElementById('imgStage');
        var pt=document.getElementById('facePatch');
        if(!stage) return JSON.stringify({err:'NO_STAGE'});
        if(!pt) return JSON.stringify({err:'NO_PT'});
        if(pt.style.display==='none') return JSON.stringify({err:'PT_HIDDEN'});
        var main=stage.querySelector('img:not(#facePatch)');
        if(!main) return JSON.stringify({err:'NO_MAIN'});
        var mr=main.getBoundingClientRect();
        var pr=pt.getBoundingClientRect();
        return JSON.stringify({
          main_box:[Math.round(mr.left),Math.round(mr.top),Math.round(mr.width),Math.round(mr.height)],
          patch_box:[Math.round(pr.left),Math.round(pr.top),Math.round(pr.width),Math.round(pr.height)],
          main_off:[main.offsetLeft,main.offsetTop,main.offsetWidth,main.offsetHeight],
          tf:main.style.transform
        });
      }catch(e){ return JSON.stringify({err:'EX:'+String(e)}); }})()""")
    print(' ', d3)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass