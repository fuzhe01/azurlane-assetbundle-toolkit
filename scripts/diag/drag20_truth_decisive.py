#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""决定性探针：一次性回答 drag20 真相的四个关键问题。
Q1 分屏线本体(632 ArtMesh858/633 FanMeng)是不是某个 hitArea 的 drawable？
Q2 强制 orch.onDown('touch_drag20') + onMove，MoveCamera 是否变、817 是否进画？
Q3 拖一个真实命中的 zone（touch_drag11），哪个参数变？
Q4 参数 id 的真实读法（修正 getParameterId）
"""
import json, os, sys, time
ROOT=r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0,os.path.join(ROOT,'scripts','diag'))
os.environ['AL_REUSE_BROWSER']='0'
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper
from siren_debug import FIND_APP,SELECT,FIND_CTX,CAMERA
BASE='http://127.0.0.1:5180/'
OUT=os.path.join(ROOT,'.diag','drag20_decisive.json')

JS=r"""
(function(){
  try{
    var ctx=window.__sirenCtx, im=ctx.model.internalModel, core=im.coreModel, model=ctx.model, orch=ctx.orch;
    var W=ctx.app.screen.width,H=ctx.app.screen.height;
    var areas=im.hitAreas||{}, out={W:W,H:H};

    // Q1: 所有 hitArea 的 index -> 找有没有 632/633（分屏线本体）
    var idx2name={};
    for(var n in areas){idx2name[areas[n].index]=n;}
    out.idx632_zone=idx2name[632]||null;
    out.idx633_zone=idx2name[633]||null;
    out.idx768_zone=idx2name[768]||null;
    out.all_area_indexes=Object.keys(areas).map(function(n){return {name:n,index:areas[n].index,id:areas[n].id};});

    // Q4: 参数 id 真实读法
    var raw=core.getModel?core.getModel():core;
    var pidSample=null;
    try{
      var ids=raw.parameters&&raw.parameters.ids;
      var mcIdx=core.getParameterIndex?core.getParameterIndex('MoveCamera'):-1;
      var p373Idx=core.getParameterIndex?core.getParameterIndex('Param373'):-1;
      out.mcIdx=mcIdx;out.p373Idx=p373Idx;
      out.paramIdsCount=ids?ids.length:0;
      out.mcRawId=(ids&&mcIdx>=0)?String(ids[mcIdx]):null;
      out.p373RawId=(ids&&p373Idx>=0)?String(ids[p373Idx]):null;
      // getParameterId 返回什么
      var gpid=core.getParameterId?core.getParameterId(Math.max(0,mcIdx)):null;
      pidSample={type:typeof gpid,str:String(gpid),keys:(gpid&&typeof gpid==='object')?Object.keys(gpid).slice(0,8):null,
        getString:(gpid&&gpid.getString)?gpid.getString():null};
    }catch(e){pidSample={err:String(e)};}
    out.pidSample=pidSample;

    function bbox(idx){
      var v=im.getDrawableVertices(idx)||[];if(!v.length)return null;
      var mn=[Infinity,Infinity],mx=[-Infinity,-Infinity];
      for(var j=0;j<v.length;j+=2){var p=model.toGlobal({x:v[j],y:v[j+1]});
        mn[0]=Math.min(mn[0],p.x);mn[1]=Math.min(mn[1],p.y);mx[0]=Math.max(mx[0],p.x);mx[1]=Math.max(mx[1],p.y);}
      return {min:mn.map(function(x){return +x.toFixed(1);}),max:mx.map(function(x){return +x.toFixed(1);})};
    }
    function pv(n){var i=core.getParameterIndex?core.getParameterIndex(n):-1;return i>=0?+core.getParameterValueByIndex(i).toFixed(4):null;}
    function progress(){return {mc:pv('MoveCamera'),p373:pv('Param373'),d817:bbox(817),d632:bbox(632)};}

    // Q2: 强制激活 drag20 机器
    before=progress();
    var m=orch.machines.filter(function(x){return x.drawAbleName==='TouchDrag20';})[0];
    out.drag20machine={found:!!m,parameterName:m&&m.parameterName,offsetX:m&&m.offsetX,
      parsIdx:m&&m.parameterName?orch.paramIndex(m.parameterName):-1};
    var q2={};
    try{
      orch.onDown('touch_drag20',{x:100,y:100});
      q2.afterDown={active:m._active,prog:progress()};
      orch.onMove({x:300,y:100});   // dx=200 => offsetDragX += 200/200 = 1
      q2.afterMove={offsetDragX:m.offsetDragX,target:m.parameterTargetValue,
        value:m.parameterValue,prog:progress()};
      // 让 core.update 跑一拍（调 orch.step 如果有）
      if(orch.step)orch.step(0.5);
      q2.afterStep={target:m.parameterTargetValue,value:m.parameterValue,prog:progress()};
      orch.onUp('touch_drag20',{x:300,y:100});
      q2.afterUp={active:m._active,target:m.parameterTargetValue,prog:progress()};
    }catch(e){q2.err=String(e);}
    out.q2=q2;

    // 恢复：reset machine
    try{m.reset();}catch(e){}

    return JSON.stringify(out);
  }catch(e){return JSON.stringify({err:String(e),stack:(e.stack||'').slice(0,500)});}
})()
"""

def connect():
    pg=cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',win=(1280,800),tag='d20dec')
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
    for k in ['idx632_zone','idx633_zone','idx768_zone','mcIdx','p373Idx','mcRawId','p373RawId','pidSample','drag20machine','q2']:
        print(k+':',json.dumps(d.get(k),ensure_ascii=False))

if __name__=='__main__':main()
