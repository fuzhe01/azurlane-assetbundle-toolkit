#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最终探针：anchorSweep fixAll(817 出画是否参数污染) + SIREN 注入/强制触发面 + 全 clip 进画扫描。
"""
import json, os, sys, time
ROOT=r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0,os.path.join(ROOT,'scripts','diag'))
os.environ['AL_REUSE_BROWSER']='0'
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper
from siren_debug import FIND_APP,SELECT,FIND_CTX,CAMERA
BASE='http://127.0.0.1:5180/'
OUT=os.path.join(ROOT,'.diag','drag20_final.json')

JS=r"""
(function(){
  try{
    var ctx=window.__sirenCtx, im=ctx.model.internalModel, core=im.coreModel, model=ctx.model;
    var out={};
    function bbox(idx){
      var v=im.getDrawableVertices(idx)||[];if(!v.length)return null;
      var mn=[Infinity,Infinity],mx=[-Infinity,-Infinity];
      for(var j=0;j<v.length;j+=2){var p=model.toGlobal({x:v[j],y:v[j+1]});
        mn[0]=Math.min(mn[0],p.x);mn[1]=Math.min(mn[1],p.y);mx[0]=Math.max(mx[0],p.x);mx[1]=Math.max(mx[1],p.y);}
      return {min:mn.map(function(x){return +x.toFixed(0);}),max:mx.map(function(x){return +x.toFixed(0);})};
    }
    var W=ctx.app.screen.width,H=ctx.app.screen.height;
    function sane(idx){var b=bbox(idx);return b && b.max[0]>=0 && b.min[0]<=W && b.max[1]>=0 && b.min[1]<=H;}
    out.orig817=bbox(817);out.sane817=sane(817);

    // anchorSweep.fixAll: 全部参数设 moc 默认 → 817 是否回画
    var n=core.getParameterCount(),orig=[];
    for(var i=0;i<n;i++)orig.push(core.getParameterValueByIndex(i));
    for(var i=0;i<n;i++)core.setParameterValueByIndex(i,core.getParameterDefaultValue(i));
    core.update();
    out.fixAll817={bbox:bbox(817),sane:sane(817)};
    for(var i=0;i<n;i++)core.setParameterValueByIndex(i,orig[i]);
    core.update();

    // 逐参数拉到 range 两端，看 817 能否进画（找形变源）
    var raw=core.getModel?core.getModel():core;
    var ids=raw.parameters&&raw.parameters.ids;
    var movers=[];
    for(var i=0;i<n;i++){
      var lo=core.getParameterMinimumValue?core.getParameterMinimumValue(i):-1;
      var hi=core.getParameterMaximumValue?core.getParameterMaximumValue(i):1;
      var id=ids?String(ids[i]):String(i);
      // 只试显著影响的参数（跳过纯开关），试 hi 与 lo
      [lo,hi].forEach(function(val){
        core.setParameterValueByIndex(i,val);core.update();
        if(sane(817))movers.push({idx:i,id:id,val:+val.toFixed(2),bbox:bbox(817)});
      });
      core.setParameterValueByIndex(i,orig[i]);core.update();
    }
    out.canBring817InView=movers.slice(0,20);
    out.canBring817InView_count=movers.length;

    // SIREN 注入/强制触发面
    var app=window.__sirenApp||{};
    out.appKeys=Object.keys(app);
    var inj={};
    ['showInject','inject','showDebug','trigger','triggers','activeTrigger'].forEach(function(k){
      try{var v=app[k];inj[k]=v&&v.value!==undefined?('ref:'+String(v.value)):typeof v;}catch(e){inj[k]='ERR';}
    });
    out.injectUI=inj;
    // App setupState 全部键
    out.appAllKeys=Object.keys(app);

    return JSON.stringify(out);
  }catch(e){return JSON.stringify({err:String(e),stack:(e.stack||'').slice(0,500)});}
})()
"""

def connect():
    pg=cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',win=(1280,800),tag='d20fin')
    try:pg.cmd('Page.enable');pg.cmd('Page.navigate',{'url':BASE});time.sleep(10)
    except Exception as e:print('导航警告',str(e)[:80])
    pg.ev(FIND_APP);pg.ev(SELECT%{'name':json.dumps('ougen_8')});time.sleep(7);pg.ev(FIND_CTX)
    return pg

def main():
    pg=connect()
    raw=pg.ev(JS)
    d=json.loads(raw) if isinstance(raw,str) and raw.startswith('{') else {'raw':raw}
    open(OUT,'w',encoding='utf-8').write(json.dumps(d,ensure_ascii=False,indent=2))
    print('已写',OUT,os.path.getsize(OUT)//1024,'KB')
    for k in ['orig817','sane817','fixAll817','canBring817InView_count','canBring817InView','appAllKeys','injectUI']:
        v=d.get(k)
        print(k+':',json.dumps(v,ensure_ascii=False)[:1200] if k!='canBring817InView' else json.dumps((v or [])[:6],ensure_ascii=False))

if __name__=='__main__':main()
