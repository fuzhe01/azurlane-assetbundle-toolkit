"""验证 3D 宿舍入口：tab 存在 + 点击能打开 room3d.html + room3d 能加载。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='dormtab')
try:
    time.sleep(12)
    print('tab 列表:', pg.ev(r"""(function(){
      var tl=document.getElementById('mTabs'); if(!tl) return 'NO';
      var a=[];
      for(var i=0;i<tl.children.length;i++){
        var c=tl.children[i];
        if(c.dataset&&c.dataset.k) a.push(c.dataset.k+':'+
          (c.classList.contains('dis')?'dis':'ok'));
      }
      return a.join(' ');})()"""))
    print('dorm3d tab 文本:', pg.ev(r"""(function(){
      var tl=document.getElementById('mTabs');
      for(var i=0;i<tl.children.length;i++){
        if(tl.children[i].dataset&&tl.children[i].dataset.k==='dorm3d')
          return tl.children[i].textContent;
      }
      return 'NOT_FOUND';})()"""))
    # 验证 onclick 会 window.open（拦一下 window.open 看是否被调用）
    print('onclick 行为:', pg.ev(r"""(function(){
      var tl=document.getElementById('mTabs');
      for(var i=0;i<tl.children.length;i++){
        var c=tl.children[i];
        if(c.dataset&&c.dataset.k==='dorm3d'){
          var called=null;
          var orig=window.open;
          window.open=function(u,t){ called=u+'|'+t; return null; };
          try{ c.click(); }catch(e){}
          window.open=orig;
          return called||'NOT_CALLED';
        }
      }
      return 'NO_TAB';})()"""))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

# 验证 room3d.html 本身能打开
pg2 = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/room3d.html',
                           win=(1400, 900), tag='room3d')
try:
    time.sleep(15)
    r = pg2.ev(r"""(function(){
      return JSON.stringify({
        title:document.title,
        hasCanvas:!!document.querySelector('canvas'),
        canvases:document.querySelectorAll('canvas').length,
        err:(window.__room3dErr||window.__dormErr||null),
        bodyLen:document.body?document.body.innerText.length:0
      });})()""")
    print('\nroom3d.html:', r)
finally:
    try:
        cdp_helper.release_page(pg2)
    except Exception:
        pass