"""验证 room3d.html 能真正加载 Dorm3D 场景。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/room3d.html'
ok = True

pg = cdp_helper.open_page(URL, win=(1600, 1000), tag='room3d')
try:
    time.sleep(10)
    r = pg.ev("""(function(){
      try{
        var out={};
        out.title=document.title;
        out.bootErr=(window.__bootErr||window.__err||null);
        // canvas 是否存在且有尺寸
        var cv=document.querySelector('canvas');
        out.hasCanvas=!!cv;
        out.canvW=cv?cv.width:0; out.canvH=cv?cv.height:0;
        // 是否有 3D 渲染（看 WebGL 上下文）
        if(cv){
          try{ out.gl=!!(cv.getContext('webgl2')||cv.getContext('webgl')); }catch(e){}
        }
        // 找加载状态文本
        var txt=(document.body.innerText||'').slice(0,400);
        out.textHead=txt.replace(/\\s+/g,' ').slice(0,200);
        out.hasError=/错误|失败|缺 |404|Error/.test(txt);
        out.charErr=(window.S&&window.S.charError)?String(window.S.charError).slice(0,80):null;
        out.onChar=(window.S&&window.S.on)?!!window.S.on.char:null;
        out.charLoaded=!!(window.S&&window.S.char);
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""")
    d = json.loads(r)
    print('title  :', d.get('title'))
    print('canvas :', d.get('hasCanvas'), d.get('canvW'), 'x', d.get('canvH'),
          ' gl:', d.get('gl'))
    print('文本头 :', d.get('textHead'))
    print('含错误 :', d.get('hasError'))
    for n, good in [
        ('页面能打开、有 canvas', d.get('hasCanvas') is True),
        ('canvas 有尺寸', (d.get('canvW') or 0) > 0),
        ('WebGL 上下文可用', d.get('gl') is True),
        ('无加载错误', d.get('hasError') is False),
    ]:
        print(f"  [{'PASS' if good else 'FAIL'}] {n}")
        if not good:
            ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)