#!/usr/bin/env python3
"""SIREN 实时调试工具（CDP + Vue 组件树）。

## 为什么需要
SIREN 的 ctx 在 Vue 组件内部，无全局出口。通过 DOM 的 `__vueParentComponent`
链能拿到组件 setupState，进而访问 ctx.model / coreModel / App 的 activeModel。

## 能力
  --select ougen_8      通过 App 组件设 activeModel（免手动点侧栏）
  --install-trace       在 coreModel.update 上挂全参数采样器（帧级）
  --start / --dump      开始记录 / 导出采样
  --camera              打印 SIREN 取景后的 model.scale/position（对齐用）

## 用法（一次会话可组合）
  py -3 scripts/diag/siren_debug.py --select ougen_8 --camera --install-trace
  # 用户操作页面后
  py -3 scripts/diag/siren_debug.py --dump

⚠️ 每次调用会开新浏览器（cdp_helper.open_page）。若要保持同一页面，
   在一个调用里做完选择+装探针，然后等用户操作，再 --dump。
"""
import argparse
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

BASE = 'http://127.0.0.1:5180/'
OUT = os.path.join(ROOT, '.diag', 'siren_trace.json')

# 找 App 组件（有 MODELS / activeModel）
FIND_APP = r"""
(function(){
  try{
    var all=document.querySelectorAll('*');
    for(var i=0;i<all.length;i++){
      var c=all[i].__vueParentComponent; var d=0;
      while(c && d<20){
        var s=c.setupState||{};
        if(s.activeModel!==undefined || s.MODELS!==undefined){
          window.__sirenApp=s;
          return JSON.stringify({found:true, keys:Object.keys(s).slice(0,15)});
        }
        c=c.parent; d++;
      }
    }
    return JSON.stringify({found:false});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

SELECT = r"""
(function(name){
  try{
    var app=window.__sirenApp; if(!app) return 'NO_APP';
    var models=(app.MODELS&&app.MODELS.value)||app.MODELS||[];
    var hit=null;
    for(var i=0;i<models.length;i++){
      var m=models[i];
      if(m && (m.painting===name || String(m.url||'').indexOf(name)>=0)){hit=m;break;}
    }
    if(!hit) return JSON.stringify({err:'NOT_FOUND', sample:models.slice(0,3).map(function(m){return m&&m.painting;})});
    if(app.activeId && app.activeId.value!==undefined) app.activeId.value=name;
    if(app.activeModel && app.activeModel.value!==undefined) app.activeModel.value=hit;
    return JSON.stringify({ok:true, url:hit.url});
  }catch(e){return JSON.stringify({err:String(e)});}
})(%(name)s)
"""

FIND_CTX = r"""
(function(){
  try{
    var all=document.querySelectorAll('*');
    for(var i=0;i<all.length;i++){
      var c=all[i].__vueParentComponent; var d=0;
      while(c && d<20){
        var s=c.setupState||{};
        var ctx=s.ctx;
        if(ctx && ctx.model && ctx.model.internalModel && ctx.model.internalModel.coreModel){
          window.__sirenCtx=ctx;
          return JSON.stringify({found:true, painting:ctx.painting||null});
        }
        c=c.parent; d++;
      }
    }
    return JSON.stringify({found:false});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

CAMERA = r"""
(function(){
  try{
    var ctx=window.__sirenCtx; if(!ctx||!ctx.model) return 'NO_CTX';
    var m=ctx.model, im=m.internalModel;
    return JSON.stringify({
      scale:+m.scale.x.toFixed(5), x:+m.x.toFixed(2), y:+m.y.toFixed(2),
      screenW:ctx.app?ctx.app.screen.width:null, screenH:ctx.app?ctx.app.screen.height:null,
      ppu:im?im.pixelsPerUnit:null,
      l2dOffset:ctx.l2dOffset||null, mainuiShift:ctx.mainuiShift?ctx.mainuiShift.l2d_shift:null,
      dragScale:ctx.dragScale
    });
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

INSTALL_TRACE = r"""
(function(){
  try{
    if(window.__sirenTraceOn) return JSON.stringify({already:true});
    var ctx=window.__sirenCtx; if(!ctx||!ctx.model||!ctx.model.internalModel) return 'NO_CTX';
    var core=ctx.model.internalModel.coreModel;
    window.__sirenSamples=[];
    var orig=core.update.bind(core);
    var n=core.getParameterCount?core.getParameterCount():0;
    core.update=function(){
      var r=orig.apply(this,arguments);
      try{
        if(window.__sirenRecording && window.__sirenSamples.length<5000){
          var snap={t:Math.round(performance.now()), v:{}};
          for(var i=0;i<n;i++){
            try{
              var id=core.getParameterId?core.getParameterId(i):null;
              var nm=id&&id.getString?id.getString():String(i);
              snap.v[nm]=+core.getParameterValueByIndex(i).toFixed(3);
            }catch(e){}
          }
          window.__sirenSamples.push(snap);
        }
      }catch(e){}
      return r;
    };
    window.__sirenTraceOn=true;
    return JSON.stringify({ok:true, paramCount:n});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--select')
    ap.add_argument('--camera', action='store_true')
    ap.add_argument('--install-trace', action='store_true')
    ap.add_argument('--start', action='store_true')
    ap.add_argument('--dump', action='store_true')
    args = ap.parse_args()

    # ⚠️ cdp_helper.open_page 直接开 vite 首页会 "no CDP tab"（实测），
    # 但先开普通静态页再 Page.navigate 到 SIREN 就能正常工作。
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',
                              win=(1280, 800), tag='sirendbg')
    try:
        pg.cmd('Page.enable')
        pg.cmd('Page.navigate', {'url': BASE})
        time.sleep(10)
    except Exception as e:
        print('导航警告:', str(e)[:80])
    print('页面:', pg.ev('document.title'))

    if args.dump:
        n = pg.ev("String((window.__sirenSamples||[]).length)")
        print('采样帧数:', n)
        data = pg.ev("JSON.stringify(window.__sirenSamples||[])")
        with open(OUT, 'w', encoding='utf-8') as f:
            f.write(data or '[]')
        print('已写', OUT, os.path.getsize(OUT) // 1024, 'KB')
        return

    if args.select or args.camera or args.install_trace:
        print('找 App:', pg.ev(FIND_APP))

    if args.select:
        q = json.dumps(args.select)
        print('选模型:', pg.ev(SELECT % {'name': q}))
        time.sleep(6)

    if args.camera or args.install_trace:
        print('找 ctx:', pg.ev(FIND_CTX))

    if args.camera:
        print('取景:', pg.ev(CAMERA))

    if args.install_trace:
        print('装探针:', pg.ev(INSTALL_TRACE))

    if args.start:
        pg.ev("window.__sirenRecording=true")
        print('已开始记录 —— 现在操作 SIREN 页面，完成后 --dump')


if __name__ == '__main__':
    main()
