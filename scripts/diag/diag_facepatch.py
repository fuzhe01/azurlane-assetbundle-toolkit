"""诊断：为什么 facePatch 元素不存在。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8'
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='facepatch')
try:
    time.sleep(10)
    # 切静态立绘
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

    print('=== 1. 静态立绘视图的 DOM ===')
    d = pg.ev("""(function(){
      var mv=document.getElementById('mView');
      var stage=document.getElementById('imgStage');
      var out={};
      out.hasView=!!mv; out.hasStage=!!stage;
      if(stage){
        out.stageHTML=stage.innerHTML.slice(0,400).replace(/\\s+/g,' ');
        out.stageChildren=stage.children.length;
        var imgs=stage.querySelectorAll('img');
        out.nImg=imgs.length;
        out.imgIds=[];
        imgs.forEach(function(x){out.imgIds.push(x.id||'(no-id)');});
      }
      out.hasFaceBar=!!document.getElementById('faceBar');
      out.hasPatch=!!document.getElementById('facePatch');
      out.faceErr=window.__l2FaceErr||null;
      return JSON.stringify(out);})()""")
    if isinstance(d, str):
        d = json.loads(d)
    for k, v in d.items():
        print(f'  {k}: {v}')

    print()
    print('=== 2. 点表情1 后再看 ===')
    r = pg.ev("""(function(){
      var bar=document.getElementById('faceBar');
      if(!bar) return 'NO_BAR';
      var b=bar.querySelector('button[data-f="1"]');
      if(!b) return 'NO_BTN';
      b.onclick ? b.onclick() : b.click();
      return 'CLICKED';})()""")
    print('  ', r)
    time.sleep(1.5)
    d2 = pg.ev("""(function(){
      return JSON.stringify({
        hasPatch:!!document.getElementById('facePatch'),
        faceErr:window.__l2FaceErr||null,
        stageImgs:(function(){var s=document.getElementById('imgStage');
          if(!s) return null; var a=[]; s.querySelectorAll('img').forEach(function(x){a.push(x.id||'(no-id)');}); return a;})()
      });})()""")
    print('  ', d2)

    print()
    print('=== 3. mountFaceBar 是否真的跑了（看 onclick 是否绑上）===')
    d3 = pg.ev("""(function(){
      var bar=document.getElementById('faceBar');
      if(!bar) return 'NO_BAR';
      var bts=bar.querySelectorAll('button');
      var out=[];
      bts.forEach(function(b){out.push({f:b.dataset.f, hasOnclick:!!b.onclick, txt:b.innerText.trim()});});
      return JSON.stringify(out);})()""")
    print('  ', d3)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass