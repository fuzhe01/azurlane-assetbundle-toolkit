#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""drag20 真相探针：只读连 SIREN，dump hitAreas / hint dot / meshHitTest / ctx 调试面，
并可装 core.update + orch.onDown/onMove/onUp 探针后用真实鼠标事件拖分屏线抓参数变化。

用法：
  py -3 scripts/diag/drag20_truth_probe.py --dump-only
  py -3 scripts/diag/drag20_truth_probe.py --install --x 700 --y 350 --dx 300
  py -3 scripts/diag/drag20_truth_probe.py --report

不改产品代码；只用 CDP Runtime.evaluate + Input.dispatchMouseEvent。
"""
import argparse
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
os.environ['AL_REUSE_BROWSER'] = '0'  # 要干净实例，别复用池
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper
from siren_debug import FIND_APP, SELECT, FIND_CTX, CAMERA

BASE = 'http://127.0.0.1:5180/'
OUT = os.path.join(ROOT, '.diag', 'drag20_truth_dump.json')

# ---- 静态 dump：hitAreas / settings / hint dot / ctx keys / drawable 顶点 / meshHit 采样 ----
DUMP_JS = r"""
(function(){
  try{
    var ctx=window.__sirenCtx; if(!ctx||!ctx.model||!ctx.model.internalModel) return JSON.stringify({err:'NO_CTX'});
    var im=ctx.model.internalModel, core=im.coreModel, model=ctx.model;
    var W=ctx.app.screen.width, H=ctx.app.screen.height;
    var out={W:W,H:H};

    // 1. internal.hitAreas.touch_drag20 完整对象
    var areas=im.hitAreas||{};
    var a=areas['touch_drag20'];
    out.drag20_area = a ? {
      keys:Object.keys(a), id:a.id, index:a.index, name:a.name,
      json:JSON.stringify(a, function(k,v){ return (typeof v==='function')?'[fn]':v; })
    } : null;
    out.all_area_names=Object.keys(areas);
    out.drag20_pos = out.all_area_names.indexOf('touch_drag20');

    // 2. settings.hitAreas 原始数组里所有 drag20/drag 20 项 + 总数
    var sh=(im.settings&&im.settings.hitAreas)||[];
    out.settings_hitAreas_count=sh.length;
    out.settings_drag20=sh.filter(function(h){return /drag.?20/i.test((h.Id||'')+' '+(h.Name||''));});
    out.settings_all_drag=sh.filter(function(h){return /drag/i.test((h.Id||'')+' '+(h.Name||''));})
      .map(function(h){return {Id:h.Id,Name:h.Name};});

    // 3. drawable 顶点（模型坐标 + 全局坐标）
    if(a && a.index>=0){
      var v=im.getDrawableVertices(a.index)||[];
      var gv=[], mn=[Infinity,Infinity], mx=[-Infinity,-Infinity];
      for(var j=0;j<v.length;j+=2){
        var p=model.toGlobal({x:v[j],y:v[j+1]});
        gv.push([+p.x.toFixed(1),+p.y.toFixed(1)]);
        mn[0]=Math.min(mn[0],p.x);mn[1]=Math.min(mn[1],p.y);
        mx[0]=Math.max(mx[0],p.x);mx[1]=Math.max(mx[1],p.y);
      }
      out.drag20_verts={count:v.length/2, model_first:[+v[0].toFixed(1),+v[1].toFixed(1)],
        global_first:gv.slice(0,6), global_bbox:{min:mn,max:mx}};
      try{
        var ids=Array.from((core.getModel?core.getModel():core).drawables.ids);
        out.drag20_geom={drawableIdAtIdx:ids[a.index], index:a.index,
          indices:Array.from(core.getDrawableVertexIndices(a.index)||[])};
      }catch(e){out.drag20_geom={err:String(e)};}
    }

    // 4. hint layer 与 drag20 dot/label（stage children 里找 Container）
    var stage=ctx.app.stage;
    out.stage_children=stage.children.map(function(c,i){
      return {i:i,type:c.constructor.name,n:c.children?c.children.length:0,vis:c.visible};
    });
    var hl=null;
    for(var i=0;i<stage.children.length;i++){
      var c=stage.children[i];
      if(c.children && c.children.length===out.all_area_names.length*2){hl=c;break;}
    }
    out.hint_layer_found=!!hl;
    if(hl && out.drag20_pos>=0){
      var dot=hl.children[out.drag20_pos*2], lab=hl.children[out.drag20_pos*2+1];
      out.drag20_hint={
        dot_pos:{x:+dot.position.x.toFixed(2),y:+dot.position.y.toFixed(2)},
        dot_visible:dot.visible,
        label_pos:{x:+lab.position.x.toFixed(2),y:+lab.position.y.toFixed(2)},
        label_text:lab.text, label_visible:lab.visible
      };
      // 顺便 dump 全部可见 dot（画布内的），看究竟有哪些分区画了点
      var dots=[];
      for(var j=0;j<out.all_area_names.length;j++){
        var d=hl.children[j*2], l=hl.children[j*2+1];
        if(d.visible) dots.push({name:out.all_area_names[j],text:l.text,
          x:+d.position.x.toFixed(1),y:+d.position.y.toFixed(1)});
      }
      out.visible_hint_dots=dots;
    }

    // 5. ctx 上所有可用调试字段（字段名 + 简短类型）
    var ck={};
    for(var k in ctx){
      try{var t=typeof ctx[k]; ck[k]= (t==='object'&&ctx[k])?('obj:'+(ctx[k].constructor&&ctx[k].constructor.name||'?')):t;}
      catch(e){ck[k]='ERR';}
    }
    out.ctx_keys=ck;

    // 6. 画布内 meshHitTest 采样（复刻 hitTest.js）：统计每个分区命中点数
    function inTri(px,py,ax,ay,bx,by,cx,cy){
      var area=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax); if(area===0) return false;
      var d1=(px-bx)*(ay-by)-(ax-bx)*(py-by),d2=(px-cx)*(by-cy)-(bx-cx)*(py-cy),d3=(px-ax)*(cy-ay)-(cx-ax)*(py-ay);
      return !((d1<0||d2<0||d3<0)&&(d1>0||d2>0||d3>0));
    }
    function hitsAt(x,y){
      var p={x:x,y:y}; model.toModelPosition(p,p);
      var res=[];
      for(var name in areas){
        var ar=areas[name], idx=ar.index;
        if(idx===undefined||idx<0) continue;
        var pos=im.getDrawableVertices(idx), ind=core.getDrawableVertexIndices(idx);
        if(!pos||!ind||!ind.length) continue;
        for(var t=0;t<ind.length && res.indexOf(name)<0;t+=3){
          var ia=ind[t]*2,ib=ind[t+1]*2,ic=ind[t+2]*2;
          if(inTri(p.x,p.y,pos[ia],pos[ia+1],pos[ib],pos[ib+1],pos[ic],pos[ic+1])) res.push(name);
        }
      }
      return res;
    }
    var N=24, hitCount={}, drag20Hits=[];
    for(var i=0;i<=N;i++) for(var j=0;j<=N;j++){
      var x=W*i/N, y=H*j/N;
      var hs=hitsAt(x,y);
      for(var q=0;q<hs.length;q++){hitCount[hs[q]]=(hitCount[hs[q]]||0)+1;
        if(hs[q]==='touch_drag20'&&drag20Hits.length<20) drag20Hits.push([+x.toFixed(1),+y.toFixed(1)]);}
    }
    out.meshhit_counts=hitCount;
    out.meshhit_drag20_samples=drag20Hits;

    // 7. 找分屏线候选 artmesh：drawable id 含 632/633/ArtMesh858/FanMeng 或 opacity 可见的大网格
    var cand=[];
    var dc=core.getDrawableCount?core.getDrawableCount():0;
    var raw=(core.getModel?core.getModel():core);
    var dids=raw.drawables.ids;
    for(var d=0;d<dc;d++){
      var id=String(dids[d]||'');
      if(/632|633|ArtMesh858|FanMeng|858|821|split|Split/i.test(id)){
        var vv=im.getDrawableVertices(d)||[];
        var g0=model.toGlobal({x:vv[0]||0,y:vv[1]||0});
        cand.push({idx:d,id:id,op:core.getDrawableOpacity?+core.getDrawableOpacity(d).toFixed(2):null,
          gx:+g0.x.toFixed(1),gy:+g0.y.toFixed(1),vn:vv.length/2});
      }
    }
    out.split_candidates=cand.slice(0,40);

    return JSON.stringify(out);
  }catch(e){return JSON.stringify({err:String(e),stack:(e.stack||'').slice(0,400)});}
})()
"""

# ---- 装探针：core.update 抓全参数 + orch.onDown/onMove/onUp 抓 zone/坐标 ----
INSTALL_JS = r"""
(function(){
  try{
    var ctx=window.__sirenCtx; if(!ctx||!ctx.model||!ctx.model.internalModel) return 'NO_CTX';
    var core=ctx.model.internalModel.coreModel;
    window.__d20={samples:[],events:[],rec:false};
    if(!window.__d20_installed){
      var orig=core.update.bind(core);
      var n=core.getParameterCount?core.getParameterCount():0;
      core.update=function(){
        var r=orig.apply(this,arguments);
        try{
          if(window.__d20.rec && window.__d20.samples.length<4000){
            var snap={t:Math.round(performance.now()),v:{}};
            var watch=['MoveCamera','Param373','Param162','Param57','Param68','Paramring','Param29'];
            for(var i=0;i<n;i++){
              var id='';
              try{var pid=core.getParameterId?core.getParameterId(i):null; id=pid&&pid.getString?pid.getString():String(i);}catch(e){}
              if(watch.indexOf(id)>=0) snap.v[id]=+core.getParameterValueByIndex(i).toFixed(3);
            }
            window.__d20.samples.push(snap);
          }
        }catch(e){}
        return r;
      };
      var orch=ctx.orch;
      if(orch){
        var od=orch.onDown.bind(orch),om=orch.onMove.bind(orch),ou=orch.onUp.bind(orch);
        orch.onDown=function(z,p){window.__d20.events.push({e:'down',z:z,p:p});return od(z,p);};
        orch.onMove=function(p){if(window.__d20.rec&&window.__d20.events.length<200)window.__d20.events.push({e:'move',p:p});return om(p);};
        orch.onUp=function(z,p){window.__d20.events.push({e:'up',z:z,p:p});return ou(z,p);};
      }
      window.__d20_installed=true;
    }
    return JSON.stringify({ok:true,paramCount:core.getParameterCount?core.getParameterCount():0,orch:!!ctx.orch});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

REPORT_JS = r"""
(function(){
  try{
    var d=window.__d20||{};
    var s=d.samples||[], ev=d.events||[];
    // 参数变化摘要
    var summary={};
    var keys={};
    s.forEach(function(x){for(var k in x.v){keys[k]=1;}});
    for(var k in keys){
      var vals=s.map(function(x){return x.v[k];}).filter(function(v){return v!==undefined;});
      if(vals.length) summary[k]={min:Math.min.apply(null,vals),max:Math.max.apply(null,vals),first:vals[0],last:vals[vals.length-1],n:vals.length};
    }
    return JSON.stringify({sampleCount:s.length,eventCount:ev.length,
      events:ev.slice(0,60),paramSummary:summary,
      sampleHead:s.slice(0,8),sampleTail:s.slice(-8)});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""


def connect(pg=None):
    if pg is None:
        pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',
                                  win=(1280, 800), tag='d20truth')
        try:
            pg.cmd('Page.enable')
            pg.cmd('Page.navigate', {'url': BASE})
            time.sleep(10)
        except Exception as e:
            print('导航警告:', str(e)[:100])
    return pg


def prepare(pg):
    print('找 App:', pg.ev(FIND_APP))
    print('选模型:', pg.ev(SELECT % {'name': json.dumps('ougen_8')}))
    time.sleep(7)
    print('找 ctx:', pg.ev(FIND_CTX))
    print('取景:', pg.ev(CAMERA))


def dump(pg):
    raw = pg.ev(DUMP_JS)
    if isinstance(raw, str) and raw.startswith('{'):
        data = json.loads(raw)
    else:
        data = {'raw': raw}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print('已写', OUT, os.path.getsize(OUT) // 1024, 'KB')
    # 摘要打印
    print('canvas:', data.get('W'), 'x', data.get('H'))
    print('drag20_area:', data.get('drag20_area'))
    print('settings_drag20:', data.get('settings_drag20'))
    print('drag20_verts:', data.get('drag20_verts'))
    print('drag20_hint:', data.get('drag20_hint'))
    print('hint_layer_found:', data.get('hint_layer_found'))
    print('visible_hint_dots count:', len(data.get('visible_hint_dots', [])))
    print('meshhit_drag20_samples:', data.get('meshhit_drag20_samples'))
    print('meshhit_counts top:', sorted((data.get('meshhit_counts') or {}).items(), key=lambda x: -x[1])[:12])
    print('split_candidates:', data.get('split_candidates'))
    print('ctx_keys:', data.get('ctx_keys'))
    return data


def install_and_drag(pg, x, y, dx, dy, steps):
    print('装探针:', pg.ev(INSTALL_JS))
    pg.ev('window.__d20.rec=true')
    # 先 hover 到起点，再按下，逐步移动，松开
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x, 'y': y})
    time.sleep(0.2)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': x, 'y': y,
                                        'button': 'left', 'clickCount': 1})
    for i in range(1, steps + 1):
        nx = x + dx * i / steps
        ny = y + dy * i / steps
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': nx, 'y': ny,
                                            'button': 'left'})
        time.sleep(0.12)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(1.0)
    pg.ev('window.__d20.rec=false')
    report = pg.ev(REPORT_JS)
    print('拖后报告:', report)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump-only', action='store_true')
    ap.add_argument('--install', action='store_true')
    ap.add_argument('--report', action='store_true')
    ap.add_argument('--x', type=float, default=700)
    ap.add_argument('--y', type=float, default=350)
    ap.add_argument('--dx', type=float, default=300)
    ap.add_argument('--dy', type=float, default=0)
    ap.add_argument('--steps', type=int, default=12)
    args = ap.parse_args()

    pg = connect()
    prepare(pg)
    if args.dump_only:
        dump(pg)
    elif args.install:
        dump(pg)
        install_and_drag(pg, args.x, args.y, args.dx, args.dy, args.steps)
    elif args.report:
        print('报告:', pg.ev(REPORT_JS))
    else:
        dump(pg)


if __name__ == '__main__':
    main()
