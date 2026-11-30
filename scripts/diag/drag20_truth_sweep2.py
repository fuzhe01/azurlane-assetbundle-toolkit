#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sweep2：修正字段名(parameterName)+找 MoveCamera 驱动源+真实拖分屏线。
1) dump 所有 machines 的 parameterName / relation / mode
2) 找 parameterName==MoveCamera 的机器（应在 i=12 TouchDrag20）
3) 在画布内对 24×24 采样点调 orch.zoneOrder + meshHitTest，找 routeWinner==touch_drag20 的点（预期 0）
4) 真实拖动：先找分屏线屏幕位置（Param373 扫），拖它，抓 orch.onDown zone + 参数
"""
import json, os, sys, time
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
os.environ['AL_REUSE_BROWSER'] = '0'
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper
from siren_debug import FIND_APP, SELECT, FIND_CTX, CAMERA

BASE='http://127.0.0.1:5180/'
OUT=os.path.join(ROOT,'.diag','drag20_sweep2.json')

MACH_JS = r"""
(function(){
  try{
    var ctx=window.__sirenCtx, orch=ctx.orch;
    var ms=(orch&&orch.machines||[]).map(function(m,i){
      return {i:i,id:m.id,zone:m.drawAbleName,parameterName:m.parameterName,
        mode:m.mode, type:m.actionTrigger&&m.actionTrigger.type,
        action:m.actionTrigger&&m.actionTrigger.action,
        offsetX:m.offsetX,offsetY:m.offsetY,range:m.range,
        relation_parameter:m.relation_parameter,relation_value:m.relation_value,
        zoneOrder:orch.zoneOrder(m.drawAbleName)};
    });
    var mc=ms.filter(function(m){return m.parameterName==='MoveCamera';});
    // 所有 relation 引用 MoveCamera 的
    var relmc=ms.filter(function(m){return JSON.stringify(m.relation_parameter||'').indexOf('MoveCamera')>=0;});
    return JSON.stringify({machines:ms,moveCamera:mc,relationMoveCamera:relmc,
      machineCount:ms.length});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

# 画布采样：每点 hitsAt + routeWinner（名单序最大者胜）
SCAN_JS = r"""
(function(){
  try{
    var ctx=window.__sirenCtx, im=ctx.model.internalModel, core=im.coreModel, model=ctx.model, orch=ctx.orch;
    var W=ctx.app.screen.width,H=ctx.app.screen.height;
    function inTri(px,py,ax,ay,bx,by,cx,cy){
      var area=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax); if(area===0) return false;
      var d1=(px-bx)*(ay-by)-(ax-bx)*(py-by),d2=(px-cx)*(by-cy)-(bx-cx)*(py-cy),d3=(px-ax)*(cy-ay)-(cx-ax)*(py-ay);
      return !((d1<0||d2<0||d3<0)&&(d1>0||d2>0||d3>0));
    }
    function hitsAt(x,y){
      var p={x:x,y:y}; model.toModelPosition(p,p); var res=[], areas=im.hitAreas||{};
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
    function winner(hits){
      var best='',bo=-1;
      for(var i=0;i<hits.length;i++){var o=orch.zoneOrder(hits[i]);if(o<0)continue;if(o>bo){bo=o;best=hits[i];}}
      return best;
    }
    var N=24, winCount={}, drag20Pts=[], sample=[];
    for(var i=0;i<=N;i++) for(var j=0;j<=N;j++){
      var x=W*i/N,y=H*j/N; var hs=hitsAt(x,y); var w=winner(hs);
      if(w){winCount[w]=(winCount[w]||0)+1;
        if(sample.length<30) sample.push({x:Math.round(x),y:Math.round(y),hits:hs.slice(0,6),win:w});}
      if(hs.indexOf('touch_drag20')>=0 && drag20Pts.length<10) drag20Pts.push([x,y]);
    }
    return JSON.stringify({winnerCount:winCount,drag20Hits:drag20Pts,sample:sample});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

# 装探针包 onDown/onMove/onUp + core.update 只看关键参数
INSTALL_JS = r"""
(function(){
  try{
    var ctx=window.__sirenCtx, orch=ctx.orch, core=ctx.model.internalModel.coreModel;
    window.__d20={samples:[],events:[]};
    if(!window.__d20i){
      var od=orch.onDown.bind(orch),om=orch.onMove.bind(orch),ou=orch.onUp.bind(orch);
      orch.onDown=function(z,p){window.__d20.events.push({e:'down',z:z,p:p,active:orch.machines.filter(function(m){return m._active;}).map(function(m){return m.drawAbleName;})});return od(z,p);};
      orch.onMove=function(p){if(window.__d20.events.length<300)window.__d20.events.push({e:'move',p:p});return om(p);};
      orch.onUp=function(z,p){window.__d20.events.push({e:'up',z:z,p:p});return ou(z,p);};
      var orig=core.update.bind(core), n=core.getParameterCount?core.getParameterCount():0;
      var watch=['MoveCamera','Param373','Param68','Param57','Param494','Param500'];
      core.update=function(){
        var r=orig.apply(this,arguments);
        try{if(window.__d20.rec&&window.__d20.samples.length<3000){
          var s={t:Math.round(performance.now()),v:{}};
          for(var i=0;i<n;i++){try{var pid=core.getParameterId?core.getParameterId(i):null;var nm=pid&&pid.getString?pid.getString():null;if(nm&&watch.indexOf(nm)>=0)s.v[nm]=+core.getParameterValueByIndex(i).toFixed(3);}catch(e){}}
          window.__d20.samples.push(s);
        }}catch(e){}
        return r;
      };
      window.__d20i=true;
    }
    return JSON.stringify({ok:true,orch:!!orch});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

REPORT_JS = r"""
(function(){
  try{
    var d=window.__d20||{}, s=d.samples||[], ev=d.events||[];
    var out={sampleCount:s.length,eventCount:ev.length,events:ev.slice(0,80)};
    var keys={};s.forEach(function(x){for(var k in x.v)keys[k]=1;});
    var sum={};for(var k in keys){var v=s.map(function(x){return x.v[k];}).filter(function(x){return x!==undefined;});if(v.length)sum[k]={min:Math.min.apply(null,v),max:Math.max.apply(null,v),first:v[0],last:v[v.length-1],n:v.length};}
    out.params=sum; out.head=s.slice(0,6);out.tail=s.slice(-6);
    return JSON.stringify(out);
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

def connect():
    pg=cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',win=(1280,800),tag='d20s2')
    try: pg.cmd('Page.enable');pg.cmd('Page.navigate',{'url':BASE});time.sleep(10)
    except Exception as e: print('导航警告',str(e)[:80])
    pg.ev(FIND_APP); pg.ev(SELECT % {'name':json.dumps('ougen_8')}); time.sleep(7); pg.ev(FIND_CTX)
    return pg

def save(n,o):
    p=os.path.join(ROOT,'.diag',n)
    open(p,'w',encoding='utf-8').write(json.dumps(o,ensure_ascii=False,indent=2))
    print('已写',p,os.path.getsize(p)//1024,'KB')

def main():
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--drag',action='store_true')
    ap.add_argument('--x',type=float,default=737);ap.add_argument('--y',type=float,default=350)
    ap.add_argument('--dx',type=float,default=-300);ap.add_argument('--dy',type=float,default=0)
    ap.add_argument('--steps',type=int,default=12)
    args=ap.parse_args()
    pg=connect()
    raw=pg.ev(MACH_JS);d=json.loads(raw) if isinstance(raw,str) and raw.startswith('{') else {'raw':raw}
    save('drag20_mach2.json',d)
    print('MoveCamera machines:',d.get('moveCamera'))
    print('relation MoveCamera:',d.get('relationMoveCamera'))
    print('machineCount:',d.get('machineCount'))
    raw=pg.ev(SCAN_JS);d2=json.loads(raw) if isinstance(raw,str) and raw.startswith('{') else {'raw':raw}
    save('drag20_scan2.json',d2)
    print('winnerCount:',d2.get('winnerCount'))
    print('drag20Hits:',d2.get('drag20Hits'))
    print('sample:',json.dumps(d2.get('sample'),ensure_ascii=False)[:1200])
    if args.drag:
        print('装:',pg.ev(INSTALL_JS))
        pg.ev('window.__d20.rec=true')
        pg.cmd('Input.dispatchMouseEvent',{'type':'mouseMoved','x':args.x,'y':args.y});time.sleep(0.2)
        pg.cmd('Input.dispatchMouseEvent',{'type':'mousePressed','x':args.x,'y':args.y,'button':'left','clickCount':1})
        for i in range(1,args.steps+1):
            pg.cmd('Input.dispatchMouseEvent',{'type':'mouseMoved','x':args.x+args.dx*i/args.steps,'y':args.y+args.dy*i/args.steps,'button':'left'})
            time.sleep(0.12)
        pg.cmd('Input.dispatchMouseEvent',{'type':'mouseReleased','x':args.x+args.dx,'y':args.y+args.dy,'button':'left','clickCount':1})
        time.sleep(1.0);pg.ev('window.__d20.rec=false')
        rep=pg.ev(REPORT_JS)
        save('drag20_drag2.json',json.loads(rep) if isinstance(rep,str) and rep.startswith('{') else {'raw':rep})
        print('拖动报告:',rep[:3000])

if __name__=='__main__': main()
