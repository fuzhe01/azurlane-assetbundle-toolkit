#!/usr/bin/env python3
"""直接复刻 SIREN hitTest.js 的 meshHitTest，逐点测 touch_drag20 是否被命中。

关键：orch.onDown 只收到胜出 zone（machineZonesAt[0]），
若 drag20 被命中但被高 order 区压过，之前的 sweep 看不到它。

算法（hitTest.js:23-60 逐字）：
  point = {x,y}; model.toModelPosition(point, point)
  positions = internal.getDrawableVertices(idx)
  indices = core.getDrawableVertexIndices(idx)
  pointInTri(point.x, point.y, positions[a], positions[a+1], ...)
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper
from siren_debug import FIND_APP, SELECT, FIND_CTX

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',
                          win=(1280, 800), tag='mht')
pg.cmd('Page.enable')
pg.cmd('Page.navigate', {'url': 'http://127.0.0.1:5180/'})
time.sleep(10)
pg.ev(FIND_APP)
pg.ev(SELECT % {'name': json.dumps('ougen_8')})
time.sleep(6)
pg.ev(FIND_CTX)

PROBE = r"""
(function(){
  try{
    var ctx=window.__sirenCtx, model=ctx.model, im=model.internalModel, core=im.coreModel;
    var v=ctx.app.view, r=v.getBoundingClientRect();
    var W=ctx.app.screen.width, H=ctx.app.screen.height;
    function pointInTri(px,py,ax,ay,bx,by,cx,cy){
      var d1=(px-bx)*(ay-by)-(ax-bx)*(py-by);
      var d2=(px-cx)*(by-cy)-(bx-cx)*(py-cy);
      var d3=(px-ax)*(cy-ay)-(cx-ax)*(py-ay);
      return !((d1<0||d2<0||d3<0)&&(d1>0||d2>0||d3>0));
    }
    // 全部 hitArea 的 drawable index -> name（小写）
    var areas=im.hitAreas||{}, idx2name={};
    for(var n in areas){ idx2name[areas[n].index]=n; }

    function triTest(name){
      var area=areas[name]; if(!area) return {err:'NO_AREA'};
      var idx=area.index;
      var positions=im.getDrawableVertices(idx)||[];
      var indices=core.getDrawableVertexIndices?core.getDrawableVertexIndices(idx):null;
      if(!positions.length||!indices||!indices.length) return {err:'NO_MESH', idx:idx, posN:positions.length};
      var hits=[];
      var N=24;
      for(var iy=0;iy<=N;iy++)for(var ix=0;ix<=N;ix++){
        var p={x:W*ix/N, y:H*iy/N};
        model.toModelPosition(p,p);
        for(var t=0;t<indices.length;t+=3){
          var a=indices[t]*2,b=indices[t+1]*2,c=indices[t+2]*2;
          if(pointInTri(p.x,p.y,positions[a],positions[a+1],positions[b],positions[b+1],positions[c],positions[c+1])){
            hits.push([Math.round(W*ix/N),Math.round(H*iy/N)]);
            break;
          }
        }
      }
      // drawable 屏幕 bbox（用 getDrawableVertices + toGlobal，SIREN 同款）
      var mn=[1e9,1e9],mx=[-1e9,-1e9];
      for(var j=0;j<positions.length;j+=2){
        var g=model.toGlobal({x:positions[j],y:positions[j+1]});
        mn[0]=Math.min(mn[0],g.x);mn[1]=Math.min(mn[1],g.y);
        mx[0]=Math.max(mx[0],g.x);mx[1]=Math.max(mx[1],g.y);
      }
      return {idx:idx, nTris:indices.length/3, hitCount:hits.length, hits:hits.slice(0,5),
        bbox:[mn.map(Math.round),mx.map(Math.round)]};
    }
    return JSON.stringify({W:W,H:H,
      drag20:triTest('touch_drag20'),
      drag11:triTest('touch_drag11'),
      drag15:triTest('touch_drag15')});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""
r = json.loads(pg.ev(PROBE) or '{}')
print(json.dumps(r, ensure_ascii=False, indent=1)[:2500])
