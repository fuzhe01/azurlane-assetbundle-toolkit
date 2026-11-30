#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sweep3：正确播动作，逐 idle 变体看 drag20(817)/分屏线(632) 是否进画。
关键：playMotion 是 async fetch+sleep 推进，不能同步 tick；用 sleep 让自然帧跑。
"""
import json, os, sys, time
ROOT=r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0,os.path.join(ROOT,'scripts','diag'))
os.environ['AL_REUSE_BROWSER']='0'
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper
from siren_debug import FIND_APP,SELECT,FIND_CTX,CAMERA
BASE='http://127.0.0.1:5180/'
OUT=os.path.join(ROOT,'.diag','drag20_sweep3.json')

STRUCT_JS=r"""
(function(){
  try{
    var ctx=window.__sirenCtx, rt=ctx.runtime;
    var mm=rt&&(rt.motionManager||rt.model&&rt.model.internalModel&&rt.model.internalModel.motionManager);
    var rtk={}; for(var k in rt){var t=typeof rt[k];rtk[k]=(t==='object'&&rt[k])?'obj':t;}
    var groups=mm&&mm.definitions?Object.keys(mm.definitions):[];
    return JSON.stringify({runtimeKeys:rtk,hasMM:!!mm,groups:groups,
      canPlay:typeof rt.canPlay,playMotion:typeof ctx.actions.playMotion});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

HELPERS=r"""
  var ctx=window.__sirenCtx, im=ctx.model.internalModel, core=im.coreModel, model=ctx.model;
  function bbox(idx){
    var v=im.getDrawableVertices(idx)||[];if(!v.length)return null;
    var mn=[Infinity,Infinity],mx=[-Infinity,-Infinity];
    for(var j=0;j<v.length;j+=2){var p=model.toGlobal({x:v[j],y:v[j+1]});
      mn[0]=Math.min(mn[0],p.x);mn[1]=Math.min(mn[1],p.y);mx[0]=Math.max(mx[0],p.x);mx[1]=Math.max(mx[1],p.y);}
    return {min:mn.map(function(x){return +x.toFixed(1);}),max:mx.map(function(x){return +x.toFixed(1);})};
  }
  function pv(n){var i=core.getParameterIndex?core.getParameterIndex(n):-1;return i>=0?+core.getParameterValueByIndex(i).toFixed(3):null;}
  function visibleZones(){
    var areas=im.hitAreas||{},W=ctx.app.screen.width,H=ctx.app.screen.height,res=[];
    for(var name in areas){var idx=areas[name].index;if(idx===undefined||idx<0)continue;
      var b=bbox(idx);if(!b)continue;
      if(b.max[0]>=0&&b.min[0]<=W&&b.max[1]>=0&&b.min[1]<=H)res.push(name);
    }return res;
  }
"""

STATE_JS=r"""
(function(){
  try{"""+HELPERS+r"""
    return JSON.stringify({d817:bbox(817),d632:bbox(632),d633:bbox(633),
      p373:pv('Param373'),mc:pv('MoveCamera'),motion:ctx.runtime&&ctx.runtime.motion&&ctx.runtime.motion.currentGroup||null,
      visZones:visibleZones()});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

PLAY_JS=r"""
(function(g){
  try{
    var c=window.__sirenCtx;
    // idle 组用 idleIndex 选具体变体；先设 orch.idleIndex 再播 idle
    if(g.indexOf('idleN:')===0){
      var n=parseInt(g.slice(5),10);
      if(c.orch&&c.orch.changeIdleIndex)c.orch.changeIdleIndex(n);
      else if(c.orch)c.orch.idleIndex=n;
      g='idle';
    }
    c.actions.playMotion(g);return 'ok';
  }catch(e){return String(e);}
})(%s)
"""

def connect():
    pg=cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',win=(1280,800),tag='d20s3')
    try:pg.cmd('Page.enable');pg.cmd('Page.navigate',{'url':BASE});time.sleep(10)
    except Exception as e:print('导航警告',str(e)[:80])
    pg.ev(FIND_APP);pg.ev(SELECT%{'name':json.dumps('ougen_8')});time.sleep(7);pg.ev(FIND_CTX)
    return pg

def main():
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--groups',default='idle,idle2,idle3,idle4,idle5,idle6,idle7,idle8,idle9,idle10,idle11,idle12,idle13,touch_idle1,touch_idle11,touch_idle21')
    ap.add_argument('--wait',type=float,default=1.6)
    args=ap.parse_args()
    pg=connect()
    st=pg.ev(STRUCT_JS);print('结构:',st)
    st=json.loads(st) if isinstance(st,str) and st.startswith('{') else {'raw':st}
    groups=st.get('groups') or []
    want=[g.strip() for g in args.groups.split(',') if g.strip()]
    results=[]
    # 初始态
    init=pg.ev(STATE_JS);print('初始:',init[:400])
    results.append({'group':'__init__','state':json.loads(init) if isinstance(init,str) and init.startswith('{') else init})
    for g in want:
        if groups and not g.startswith('idleN:') and g not in groups:
            print('跳过(无此组):',g);continue
        r=pg.ev(PLAY_JS%json.dumps(g))
        time.sleep(args.wait)
        s=pg.ev(STATE_JS)
        d=json.loads(s) if isinstance(s,str) and s.startswith('{') else {'raw':s}
        b=d.get('d817') or {}
        print('%s -> play=%s 817=%s..%s 632=%s..%s p373=%s mc=%s visZones=%d'%(
            g,r,b.get('min'),b.get('max'),(d.get('d632') or {}).get('min'),(d.get('d632') or {}).get('max'),
            d.get('p373'),d.get('mc'),len(d.get('visZones') or [])))
        results.append({'group':g,'play':r,'state':d})
    p=os.path.join(ROOT,'.diag','drag20_sweep3.json')
    open(p,'w',encoding='utf-8').write(json.dumps(results,ensure_ascii=False,indent=2))
    print('已写',p,os.path.getsize(p)//1024,'KB')

if __name__=='__main__':main()
