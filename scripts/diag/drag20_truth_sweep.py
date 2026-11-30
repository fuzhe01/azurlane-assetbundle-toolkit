#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""drag20 真相 sweep：回答"既然 drawable 出画，用户实际拖的是什么"。
1) dump orch.machines 每台 drawAbleName/parameter/index/关键字段
2) 调 hintsCtl.update() 读 SIREN 自己对 touch_drag20 的 dots 诊断
3) 遍历 idle 全部变体 + 一组 touch_*，每条播放后读 817(drag20) 与 632(ArtMesh858) 的 global bbox
4) 在画布里找分屏线（632 进画时）逐点 meshHit 命中哪些 zone / routeWinner
5) 对候选拖动点实测：onDown zone + 哪台机器 active + MoveCamera/Param373 是否变化
"""
import argparse
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
os.environ['AL_REUSE_BROWSER'] = '0'
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper
from siren_debug import FIND_APP, SELECT, FIND_CTX, CAMERA

BASE = 'http://127.0.0.1:5180/'
OUT = os.path.join(ROOT, '.diag', 'drag20_sweep.json')

# 公共 JS 工具：model.toGlobal + drawable bbox
HELPERS = r"""
  var ctx=window.__sirenCtx, im=ctx.model.internalModel, core=im.coreModel, model=ctx.model;
  function bbox(idx){
    var v=im.getDrawableVertices(idx)||[]; if(!v.length) return null;
    var mn=[Infinity,Infinity],mx=[-Infinity,-Infinity],pts=[];
    for(var j=0;j<v.length;j+=2){
      var p=model.toGlobal({x:v[j],y:v[j+1]});
      mn[0]=Math.min(mn[0],p.x);mn[1]=Math.min(mn[1],p.y);
      mx[0]=Math.max(mx[0],p.x);mx[1]=Math.max(mx[1],p.y);
      pts.push([+p.x.toFixed(1),+p.y.toFixed(1)]);
    }
    return {n:v.length/2,min:mn.map(function(x){return +x.toFixed(1);}),
      max:mx.map(function(x){return +x.toFixed(1);}),first:pts.slice(0,4)};
  }
  function inTri(px,py,ax,ay,bx,by,cx,cy){
    var area=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax); if(area===0) return false;
    var d1=(px-bx)*(ay-by)-(ax-bx)*(py-by),d2=(px-cx)*(by-cy)-(bx-cx)*(py-cy),d3=(px-ax)*(cy-ay)-(cx-ax)*(py-ay);
    return !((d1<0||d2<0||d3<0)&&(d1>0||d2>0||d3>0));
  }
  function hitsAt(x,y){
    var p={x:x,y:y}; model.toModelPosition(p,p);
    var res=[], areas=im.hitAreas||{};
    for(var name in areas){
      var ar=areas[name], idx=ar.index; if(idx===undefined||idx<0) continue;
      var pos=im.getDrawableVertices(idx), ind=core.getDrawableVertexIndices(idx);
      if(!pos||!ind||!ind.length) continue;
      for(var t=0;t<ind.length && res.indexOf(name)<0;t+=3){
        var ia=ind[t]*2,ib=ind[t+1]*2,ic=ind[t+2]*2;
        if(inTri(p.x,p.y,pos[ia],pos[ia+1],pos[ib],pos[ib+1],pos[ic],pos[ic+1])) res.push(name);
      }
    }
    return res;
  }
"""

# 1+2: machines + hints dots
MACHINES_JS = r"""
(function(){
  try{
    """ + HELPERS + r"""
    var orch=ctx.orch;
    var ms=(orch&&orch.machines||[]).map(function(m,i){
      return {i:i,id:m.id,drawAbleName:m.drawAbleName,parameter:m.parameter,
        type:m.actionTrigger&&m.actionTrigger.type, offsetX:m.offsetX,offsetY:m.offsetY,
        startValue:m.startValue,range:m.range,parameterTargetValue:m.parameterTargetValue,
        parameterValue:m.parameterValue,_active:m._active,
        zoneOrder:orch.zoneOrder(m.drawAbleName)};
    });
    // hintsCtl.update() 的 dots 诊断
    var hd=null;
    try{var r=ctx.hintsCtl.update(); hd={dots:(r&&r.dots||[]).filter(function(d){return /drag20/i.test(d.name)||d.bad;}),state:r&&r.state};}catch(e){hd={err:String(e)};}
    // MoveCamera 机器对应 drawable bbox
    var mc=ms.filter(function(m){return m.parameter==='MoveCamera';});
    return JSON.stringify({machines:ms,moveCameraMachines:mc,
      drag20_bbox:bbox(817),artmesh858_bbox:bbox(632),fanmeng_bbox:bbox(633),
      hintsDots:hd});
  }catch(e){return JSON.stringify({err:String(e),stack:(e.stack||'').slice(0,300)});}
})()
"""

# 3: 遍历动作播放后看 bbox
SWEEP_JS = r"""
(function(grouplist){
  try{
    """ + HELPERS + r"""
    var mm=ctx.runtime?ctx.runtime.motionManager:null;
    var defs=(mm&&mm.definitions)||{};
    var groups=Object.keys(defs);
    var results=[];
    // 用页面真实 play()（ctx.actions.playMotion）而不是直接 startMotion，避免绕过
    for(var q=0;q<grouplist.length && q<40;q++){
      var g=grouplist[q];
      if(!defs[g]) continue;
      try{ctx.actions.playMotion(g);}catch(e){}
      // 同步拿一帧：手动 tick 推进到动作中段
      var app=ctx.app;
      for(var k=0;k<8;k++){try{PIXI.Ticker.shared.tick();app.render();}catch(e){}}
      results.push({group:g,d817:bbox(817),d632:bbox(632),
        p373:(function(){var i=core.getParameterIndex?core.getParameterIndex('Param373'):-1;return i>=0?+core.getParameterValueByIndex(i).toFixed(2):null;})(),
        mc:(function(){var i=core.getParameterIndex?core.getParameterIndex('MoveCamera'):-1;return i>=0?+core.getParameterValueByIndex(i).toFixed(2):null;})()});
    }
    return JSON.stringify({groups:groups,results:results});
  }catch(e){return JSON.stringify({err:String(e),stack:(e.stack||'').slice(0,300)});}
})(%s)
"""

# 4: 找画布内分屏线附近的命中（给定 y 扫描 x）
SCAN_JS = r"""
(function(){
  try{
    """ + HELPERS + r"""
    var W=ctx.app.screen.width,H=ctx.app.screen.height;
    // 632 的 bbox
    var b=bbox(632);
    var rows=[];
    // 在 632 bbox 覆盖的 y 带里逐点扫描 hitsAt
    var y0=Math.max(0,Math.floor(b.min[1])),y1=Math.min(H,Math.ceil(b.max[1]));
    for(var y=y0;y<=y1;y+=Math.max(1,Math.floor((y1-y0)/8)||1)){
      var row={y:y,hits:[]};
      for(var x=0;x<=W;x+=25){
        var hs=hitsAt(x,y);
        if(hs.length) row.hits.push({x:x,z:hs.slice(0,5)});
      }
      rows.push(row);
    }
    return JSON.stringify({b632:b,rows:rows});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""


def connect():
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',
                              win=(1280, 800), tag='d20sweep')
    try:
        pg.cmd('Page.enable')
        pg.cmd('Page.navigate', {'url': BASE})
        time.sleep(10)
    except Exception as e:
        print('导航警告:', str(e)[:100])
    print('找 App:', pg.ev(FIND_APP))
    print('选模型:', pg.ev(SELECT % {'name': json.dumps('ougen_8')}))
    time.sleep(7)
    print('找 ctx:', pg.ev(FIND_CTX))
    print('取景:', pg.ev(CAMERA))
    return pg


def save(name, obj):
    p = os.path.join(ROOT, '.diag', name)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    print('已写', p, os.path.getsize(p) // 1024, 'KB')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sweep-groups', default='idle,idle8,touch_idle1,touch_idle11,touch_idle21,touch_drag20')
    args = ap.parse_args()
    pg = connect()

    raw = pg.ev(MACHINES_JS)
    data = json.loads(raw) if isinstance(raw, str) and raw.startswith('{') else {'raw': raw}
    save('drag20_machines.json', data)
    print('moveCameraMachines:', data.get('moveCameraMachines'))
    print('drag20_bbox:', data.get('drag20_bbox'))
    print('artmesh858_bbox:', data.get('artmesh858_bbox'))
    print('hintsDots:', json.dumps(data.get('hintsDots'), ensure_ascii=False)[:1500])

    groups = [g.strip() for g in args.sweep_groups.split(',') if g.strip()]
    raw2 = pg.ev(SWEEP_JS % json.dumps(groups))
    data2 = json.loads(raw2) if isinstance(raw2, str) and raw2.startswith('{') else {'raw': raw2}
    save('drag20_sweep.json', data2)
    print('可用动作组:', data2.get('groups'))
    for r in data2.get('results', []):
        d = r.get('d817') or {}
        print('  ', r.get('group'), '817 bbox=', d.get('min'), d.get('max'),
              'p373=', r.get('p373'), 'mc=', r.get('mc'))


if __name__ == '__main__':
    main()
