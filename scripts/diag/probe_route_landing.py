#!/usr/bin/env python3
"""验证 ResolveRoute 采样落脚点：TouchDrag20 网格是否穿过我们的画布。

读页面内 core.getDrawableVertexPositions/TexIndices(817)，把顶点转 stage，
做 12×12 画布采样点测，找出画布内的落脚点。

判据：
  阳性：TouchDrag20 顶点全在画布外，但采样能在画布内找到属于它的点
  阴性：对纯画布外区（如 TouchDrag1）采样应找不到
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1100, 800), tag='route')
time.sleep(12)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

PROBE = r"""
(function(){
  try{
    var m=window.__l2ModelRef(); var im=m.internalModel; var c=im.coreModel;
    var cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
    var r=cv.getBoundingClientRect();
    var ppu=im.pixelsPerUnit||1;
    function stagePt(vx,vy){
      var w=m.worldTransform.apply(new PIXI.Point(vx*ppu,vy*ppu));
      var sw=(m.parent&&m.parent.width)||r.width, sh=(m.parent&&m.parent.height)||r.height;
      return {x:w.x*r.width/sw, y:w.y*r.height/sh};
    }
    function pointInTri(px,py,ax,ay,bx,by,cx,cy){
      var d1=(px-bx)*(ay-by)-(ax-bx)*(py-by);
      var d2=(px-cx)*(by-cy)-(bx-cx)*(py-cy);
      var d3=(px-ax)*(cy-ay)-(cx-ax)*(py-ay);
      return !((d1<0||d2<0||d3<0)&&(d1>0||d2>0||d3>0));
    }
    function probe(name){
      var idx=-1; var n=c.getDrawableCount();
      for(var i=0;i<n;i++){var id=c.getDrawableId(i);var s=id&&id.getString?id.getString():String(id);if(s===name){idx=i;break;}}
      if(idx<0) return {name:name, err:'NO_IDX'};
      var vp=c.getDrawableVertexPositions(idx);
      var inds=c.getDrawableVertexIndices?c.getDrawableVertexIndices(idx):null;
      var pts=[]; var inView=0;
      for(var i=0;i<vp.length;i+=2){var p=stagePt(vp[i],vp[i+1]); pts.push(p);
        if(p.x>=0&&p.y>=0&&p.x<=r.width&&p.y<=r.height) inView++;}
      // 三角形点测（用 indices；若没有则按 quad 扇形退化）
      var tris=[];
      if(inds&&inds.length){for(var t=0;t<inds.length;t+=3) tris.push([pts[inds[t]],pts[inds[t+1]],pts[inds[t+2]]]);}
      else { for(var k=0;k+3<pts.length;k+=2) tris.push([pts[k],pts[k+1],pts[k+2]]); if(pts.length>=4) tris.push([pts[0],pts[2],pts[3]]); }
      var hits=[]; var N=12;
      for(var i=0;i<=N;i++)for(var j=0;j<=N;j++){
        var x=r.width*i/N, y=r.height*j/N;
        for(var t=0;t<tris.length;t++){
          var a=tris[t][0],b=tris[t][1],cc=tris[t][2];
          if(a&&b&&cc&&pointInTri(x,y,a.x,a.y,b.x,b.y,cc.x,cc.y)){hits.push([Math.round(x),Math.round(y)]);break;}
        }
      }
      return {name:name, idx:idx, nVerts:vp.length/2, nTris:tris.length,
        inViewVerts:inView, stageSample:pts.slice(0,4).map(function(p){return [Math.round(p.x),Math.round(p.y)];}),
        canvas:[Math.round(r.width),Math.round(r.height)], hitCount:hits.length, hits:hits.slice(0,5)};
    }
    return JSON.stringify({drag20:probe('TouchDrag20'), drag1:probe('TouchDrag1')});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""
d = json.loads(pg.ev(PROBE))
print(json.dumps(d, ensure_ascii=False, indent=1)[:2000])
