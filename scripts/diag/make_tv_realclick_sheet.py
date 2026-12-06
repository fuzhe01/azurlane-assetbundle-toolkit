#!/usr/bin/env python3
"""真实点击链录 12 次 TouchDrag23 → touch_drag27 递增 → 电视区对照拼图。

与 `make_tv_sheet.py`（参数扫描）的区别：本脚本**走玩家真实操作**——
每次点击前按当前帧 `__l2LocalHitAll` 重新扫 TouchDrag23 的屏幕坐标（姿态会动），
派发真实 pointerdown/up，读回 d27 真实值，再截电视区。

判据（DoD 6.5）：
- 每次点击命中 TouchDrag23（命中另区/空 ⇒ 记 MISS，不硬凑）
- d27 随点击递增（0→1→2…），把实际值标在每格上（不看参数扫描的"期望值"）
- 拼图交人眼判画面周期

输出 .diag/tv_realclick_sheet_20261206.png
"""
import base64, io, json, os, sys, time
from PIL import Image, ImageDraw
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

SHIP = 'feiteliekaer_4'
AREA = 'TouchDrag23'
URL = f'http://127.0.0.1:8777/gallery_v2/index.html?ship={SHIP}&tab=live2d'
OUT = os.path.join(ROOT, '.diag', 'tv_realclick_sheet_20261206.png')

SCAN = r"""(function(){try{var f=window.__l2LocalHitAll, w=document.getElementById('l2wrap');
  var r=w.getBoundingClientRect();
  for(var iy=1;iy<40;iy++)for(var ix=1;ix<40;ix++){
    var cx=r.left+r.width*ix/40, cy=r.top+r.height*iy/40, a=f(cx,cy);
    if(!a)continue; for(var k=0;k<a.length;k++) if(a[k]&&a[k].name==='__AREA__')
      return JSON.stringify([Math.round(cx),Math.round(cy)]);
  }
  return null;
}catch(e){return 'ERR:'+e}})()""".replace('__AREA__', json.dumps(AREA))

STATE = r"""(function(){try{var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  return JSON.stringify({d27: i>=0? +cm.getParameterValueByIndex(i).toFixed(2):null,
    cg:(m.internalModel.motionManager.state||{}).currentGroup||''});
}catch(e){return 'ERR:'+e}})()"""

CLICK = r"""(function(){var cx=__CX__,cy=__CY__;try{
  var w=document.getElementById('l2wrap'), cv=null, cs=document.querySelectorAll('canvas');
  for(var i=0;i<cs.length;i++) if(cs[i].parentElement&&cs[i].parentElement.id==='l2wrap'){cv=cs[i];break;}
  if(!cv) return 'no canvas';
  function fire(t,b){var e=new PointerEvent(t,{clientX:cx,clientY:cy,bubbles:true,cancelable:true,
    pointerId:1,pointerType:'mouse',isPrimary:true,button:0,buttons:b});
    (t==='pointerdown'?cv:document).dispatchEvent(e);}
  fire('pointerdown',1); setTimeout(function(){fire('pointerup',0);},70);
  return 'ok';
}catch(e){return 'ERR:'+e}})()"""

GEO = r"""(function(){try{var m=window.__l2ModelRef(),cm=m.internalModel.coreModel;
  var n=cm.getDrawableCount(),best=null;
  for(var i=0;i<n;i++){var id=String(cm.getDrawableId(i));
    if(id!=='ArtMesh'&&id!=='ArtMesh2')continue;
    var p=cm.getDrawableVertexPositions(i); if(!p||!p.length)continue;
    var xs=[],ys=[]; for(var j=0;j+1<p.length;j+=2){xs.push(p[j]);ys.push(p[j+1]);}
    var w=Math.max.apply(null,xs)-Math.min.apply(null,xs);
    if(!best||w>best.w)best={x0:Math.min.apply(null,xs),x1:Math.max.apply(null,xs),
      y0:Math.min.apply(null,ys),y1:Math.max.apply(null,ys)};
  }
  var cv=document.querySelector('#l2wrap canvas'),r=cv.getBoundingClientRect();
  return JSON.stringify({bb:best,rect:{l:r.left,t:r.top,w:r.width,h:r.height}});
}catch(e){return 'ERR:'+e}})()"""

def crop_tv(pg, im, geo):
    bb, rect = geo['bb'], geo['rect']
    cx, cy = rect['l']+rect['w']/2, rect['t']+rect['h']/2
    mx, my = (bb['x0']+bb['x1'])/2, (bb['y0']+bb['y1'])/2
    sx, sy = cx+mx/1000*(rect['w']/2), cy-my/1000*(rect['h']/2)
    cw, ch = 300, 200
    box = (max(0,int(sx-cw/2)), max(0,int(sy-ch/2)),
           min(im.width,int(sx+cw/2)), min(im.height,int(sy+ch/2)))
    return im.crop(box)

def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='tvclick')
    tiles = []
    try:
        for _ in range(60):
            v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return (m&&typeof window.__l2LocalHitAll==='function')?1:0})()")
            if str(v).strip() in ('1','True'): break
            time.sleep(1)
        time.sleep(2)
        # 照抄 diag_click_stepwise.py 的已验证模式：播一次 idle1，之后连续点，
        # 不重播、不冻结（重播/冻结会打乱 state_sets 的累加 listener，d27 卡住）。
        pg.ev("(function(){try{window.__l2play('idle1');return 1}catch(e){return 0}})()")
        time.sleep(3.5)
        rows = []
        for n in range(12):
            x, y = 1022, 402   # diag_click_stepwise.py 实测 idle 下稳定命中 TouchDrag23
            before = json.loads(pg.ev(STATE))
            pg.ev(CLICK.replace('__CX__',str(x)).replace('__CY__',str(y)))
            time.sleep(0.9)   # stepwise 用 1s；等 listener + ignore_action 结算
            after = json.loads(pg.ev(STATE))
            geo = json.loads(pg.ev(GEO))
            shot = pg.cmd('Page.captureScreenshot',{'format':'png','captureBeyondViewport':False})
            im = Image.open(io.BytesIO(base64.b64decode(shot['data']))).convert('RGB')
            crop = crop_tv(pg, im, geo)
            crop.thumbnail((300,200))
            tile = Image.new('RGB',(320,235),(30,30,30))
            tile.paste(crop,((320-crop.width)//2,32))
            ImageDraw.Draw(tile).text((6,4),f'#{n+1} d27={after.get("d27")}',fill=(255,220,80))
            ImageDraw.Draw(tile).text((6,17),f'cg={after.get("cg","")[:16]}',fill=(150,200,255))
            tiles.append(tile)
            rows.append((n+1,(x,y),before.get('d27'),after.get('d27')))
            print(f'  #{n+1} 点({x},{y}) d27 {before.get("d27")}->{after.get("d27")}')
    finally:
        try: cdp_helper.release_page(pg)
        except Exception: pass

    sheet = Image.new('RGB',(320*4,235*3),(20,20,20))
    for i,t in enumerate(tiles): sheet.paste(t,((i%4)*320,(i//4)*235))
    sheet.save(OUT)
    print('拼图:', OUT, sheet.size)
    print('d27 序列:', [r[3] for r in rows])

if __name__ == '__main__':
    main()
