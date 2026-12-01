#!/usr/bin/env python3
"""验证 sweep 判据本身：事件是否真的到达 SIREN 的 onPointerDown。

修正点：事件必须派发到 ctx.app.view（gestures.js:24 pointerPos 用的），
不是 ctx.view 或任意 canvas。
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
                          win=(1280, 800), tag='ver')
pg.cmd('Page.enable')
pg.cmd('Page.navigate', {'url': 'http://127.0.0.1:5180/'})
time.sleep(10)
pg.ev(FIND_APP)
pg.ev(SELECT % {'name': json.dumps('ougen_8')})
time.sleep(6)
pg.ev(FIND_CTX)

# 确认 ctx.app.view 和 ctx.view 是否同一个
P = r"""
(function(){
  try{
    var ctx=window.__sirenCtx;
    var out={
      hasAppView: !!(ctx.app&&ctx.app.view),
      hasCtxView: !!ctx.view,
      same: (ctx.app&&ctx.app.view===ctx.view),
      appViewTag: ctx.app&&ctx.app.view?ctx.app.view.tagName:null,
      ctxViewTag: ctx.view?ctx.view.tagName:null,
      canvasCount: document.querySelectorAll('canvas').length
    };
    // 在 app.view 上装自己的 listener 确认事件到达
    window.__evtLog=[];
    if(ctx.app&&ctx.app.view){
      ctx.app.view.addEventListener('pointerdown',function(e){
        window.__evtLog.push({x:e.clientX,y:e.clientY,tag:e.target.tagName});
      });
    }
    // 劫持 orch.onDown
    var orch=ctx.orch;
    window.__zoneLog=[];
    var od=orch.onDown.bind(orch);
    orch.onDown=function(z,p){ window.__zoneLog.push(String(z||'')); return od(z,p); };
    return JSON.stringify(out);
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""
print('ctx 结构:', pg.ev(P))

# 派发到 ctx.app.view 中心
SWEEP = r"""
(function(){
  try{
    var ctx=window.__sirenCtx, v=ctx.app.view;
    var r=v.getBoundingClientRect();
    window.__evtLog=[]; window.__zoneLog=[];
    var fired=0;
    for(var yy=0.1; yy<0.95; yy+=0.08){
      for(var xx=0.1; xx<0.95; xx+=0.08){
        var cx=r.left+r.width*xx, cy=r.top+r.height*yy;
        v.dispatchEvent(new PointerEvent('pointerdown',{
          clientX:cx,clientY:cy,pointerId:1,button:0,buttons:1,bubbles:true,isPrimary:true
        }));
        v.dispatchEvent(new PointerEvent('pointerup',{
          clientX:cx,clientY:cy,pointerId:1,button:0,buttons:0,bubbles:true,isPrimary:true
        }));
        fired++;
      }
    }
    var z={}; for(var i=0;i<window.__zoneLog.length;i++){var k=window.__zoneLog[i];z[k]=(z[k]||0)+1;}
    return JSON.stringify({fired:fired, evCount:window.__evtLog.length,
      zoneCount:window.__zoneLog.length, zones:z});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""
r = json.loads(pg.ev(SWEEP) or '{}')
print('sweep:', json.dumps(r, ensure_ascii=False)[:900])
