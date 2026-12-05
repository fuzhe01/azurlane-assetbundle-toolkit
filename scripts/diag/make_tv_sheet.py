#!/usr/bin/env python3
"""把 touch_drag27=0..11 的电视区裁图拼成 4×3 对照图，供人眼判「哪两档是同一画面」。

冻结模型 + 固定其它参数，只改 d27；每档截屏后按 ArtMesh bbox 换算到屏幕像素裁电视区。
输出 .diag/tv_sheet_20261206.png（12 格，每格标注 d27=N）。

⚠️ 坐标口径：模型坐标→屏幕用「画布中心 ±1000 模型单位 ↔ 视口半宽/半高」的近似线性映射，
   只求裁出电视区供人眼判「哪两档同画面」，不作为像素级判据。本轮实测该近似足以看清 3 档循环。
   ⚠️ 别用 `diag_tv_cycle_screen.py` 的整屏 sha256 指纹判循环——呼吸/物理噪声会让它报「12 档全不同」
   的假结论（2026-12-06 被本拼图推翻）。
"""
import base64, io, json, os, sys, time
from PIL import Image, ImageDraw
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from cdp_tab import Tab

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
OUT = os.path.join(ROOT, '.diag', 'tv_sheet_20261206.png')

FREEZE = r"""(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'no model';
  m.autoUpdate=false; var cm=m.internalModel.coreModel, n=cm.getParameterCount();
  window.__base={}; for(var i=0;i<n;i++) window.__base[i]=cm.getParameterValueByIndex(i);
  window.__p27=cm.getParameterIndex('touch_drag27');
  return JSON.stringify({n:n,p27:window.__p27});
}catch(e){return 'ERR:'+e}})()"""

SET = r"""(function(){var val=__VAL__;try{
  var m=window.__l2ModelRef(), im=m.internalModel, cm=im.coreModel;
  var arr=cm._parameterValues, base=window.__base, p=window.__p27;
  for(var k in base) arr[+k]=base[+k];
  arr[p]=val;
  if(cm._savedParameters){for(var k2 in base) cm._savedParameters[+k2]=base[+k2]; cm._savedParameters[p]=val;}
  im.update(0.001);
  return 1;
}catch(e){return 'ERR:'+e}})()"""

# 电视 ArtMesh 的模型坐标 bbox + canvas 视口，换算出屏幕像素框
GEO = r"""(function(){try{
  var m=window.__l2ModelRef(), im=m.internalModel, cm=im.coreModel;
  var n=cm.getDrawableCount(), best=null;
  for(var i=0;i<n;i++){
    var id=String(cm.getDrawableId(i));
    if(id!=='ArtMesh'&&id!=='ArtMesh2') continue;
    var p=cm.getDrawableVertexPositions(i); if(!p||!p.length) continue;
    var xs=[],ys=[];
    for(var j=0;j+1<p.length;j+=2){xs.push(p[j]);ys.push(p[j+1]);}
    var w=Math.max.apply(null,xs)-Math.min.apply(null,xs);
    if(!best||w>best.w) best={x0:Math.min.apply(null,xs),x1:Math.max.apply(null,xs),
      y0:Math.min.apply(null,ys),y1:Math.max.apply(null,ys),w:w};
  }
  var cv=document.querySelector('#l2wrap canvas'); var r=cv.getBoundingClientRect();
  return JSON.stringify({bb:best,rect:{l:r.left,t:r.top,w:r.width,h:r.height}});
}catch(e){return 'ERR:'+e}})()"""

def main():
    tab = Tab(URL)
    tiles = []
    try:
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        time.sleep(3)
        tab.ev("(function(){try{window.__l2play('idle1');return 1}catch(e){return 0}})()")
        time.sleep(3.5)
        print('freeze:', tab.ev(FREEZE))
        geo = json.loads(tab.ev(GEO))
        print('geo:', geo)
        bb, rect = geo['bb'], geo['rect']
        for v in range(12):
            tab.ev(SET.replace('__VAL__', str(v)))
            time.sleep(0.15)
            shot = tab.cmd('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': False})
            im = Image.open(io.BytesIO(base64.b64decode(shot['data']))).convert('RGB')
            # 模型坐标 -> 屏幕：简化取画布中心区域（模型坐标范围约 [-1000,1000]）
            # 电视 bbox 宽度固定 328，用画布中心 + bbox 相对偏移裁一块固定大小
            cx = rect['l'] + rect['w']/2
            cy = rect['t'] + rect['h']/2
            # bbox 中心 X 相对模型中心的比例（视口半宽按 rect.w/2 对应约 ±1000 模型单位）
            mx = (bb['x0']+bb['x1'])/2
            sx = cx + mx/1000*(rect['w']/2)
            my = (bb['y0']+bb['y1'])/2
            sy = cy - my/1000*(rect['h']/2)
            cw, ch = 300, 200
            box = (max(0,int(sx-cw/2)), max(0,int(sy-ch/2)),
                   min(im.width,int(sx+cw/2)), min(im.height,int(sy+ch/2)))
            crop = im.crop(box)
            crop.thumbnail((300,200))
            tile = Image.new('RGB',(320,230),(30,30,30))
            tile.paste(crop,((320-crop.width)//2,20))
            ImageDraw.Draw(tile).text((8,4),f'd27={v}',fill=(255,220,80))
            tiles.append(tile)
            print(f'  d27={v} crop={box}')
    finally:
        tab.close()

    sheet = Image.new('RGB',(320*4,230*3),(20,20,20))
    for i,t in enumerate(tiles):
        sheet.paste(t,((i%4)*320,(i//4)*230))
    sheet.save(OUT)
    print('拼图:', OUT, sheet.size)

if __name__ == '__main__':
    main()
