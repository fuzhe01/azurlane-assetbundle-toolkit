#!/usr/bin/env python3
"""抓 SIREN 拖动分屏线时的全部参数变化。

原理：SIREN 的 ctx 在 Vue 组件内部（无全局出口），通过 DOM 的
`__vueParentComponent` 链拿到组件实例 → ctx.model.internalModel.coreModel，
然后在 coreModel.update 上挂采样器，记录每帧所有参数值，找出拖动期间变化的参数。

用法：
  py -3 scripts/diag/siren_param_trace.py          # 启动浏览器+装探针，等待用户操作
  py -3 scripts/diag/siren_param_trace.py --dump   # 只 dump 已采集的数据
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

# 从 Vue 组件树找 ctx：遍历所有 DOM 的 __vueParentComponent，找有 ctx.model 的
FIND_CTX = r"""
(function(){
  try{
    var all=document.querySelectorAll('*');
    for(var i=0;i<all.length;i++){
      var c=all[i].__vueParentComponent;
      var depth=0;
      while(c && depth<12){
        var setup=c.setupState || c.proxy || {};
        var ctx=setup.ctx || (c.proxy&&c.proxy.ctx);
        if(ctx && ctx.model && ctx.model.internalModel && ctx.model.internalModel.coreModel){
          window.__sirenCtx=ctx;
          return JSON.stringify({found:true, tag:all[i].tagName, depth:depth});
        }
        // 也试 setupState 直接展开
        if(setup.internalModel || (setup.model&&setup.model.internalModel)){
          window.__sirenCtx=setup.model||setup;
          return JSON.stringify({found:true, tag:all[i].tagName, depth:depth, via:'setup'});
        }
        c=c.parent; depth++;
      }
    }
    return JSON.stringify({found:false, domCount:all.length});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()
"""

INSTALL = r"""
(function(){
  try{
    if(window.__sirenTracerInstalled) return JSON.stringify({already:true});
    var ctx=window.__sirenCtx;
    if(!ctx||!ctx.model||!ctx.model.internalModel||!ctx.model.internalModel.coreModel)
      return JSON.stringify({err:'NO_CTX'});
    var core=ctx.model.internalModel.coreModel;
    window.__sirenSamples=[];
    var orig=core.update.bind(core);
    var n=core.getParameterCount?core.getParameterCount():0;
    core.update=function(){
      var r=orig.apply(this,arguments);
      try{
        if(window.__sirenRecording && window.__sirenSamples.length<3000){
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
    window.__sirenTracerInstalled=true;
    return JSON.stringify({ok:true, paramCount:n});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', action='store_true')
    args = ap.parse_args()

    pg = cdp_helper.open_page(BASE, win=(1200, 800), tag='sirentrace')
    time.sleep(8)
    print('页面:', pg.ev('document.title'))

    if args.dump:
        n = pg.ev("String((window.__sirenSamples||[]).length)")
        print('采样数:', n)
        data = pg.ev("JSON.stringify(window.__sirenSamples||[])")
        with open(OUT, 'w', encoding='utf-8') as f:
            f.write(data or '[]')
        print('已写入', OUT)
        return

    print('找 ctx:', pg.ev(FIND_CTX))
    print('装探针:', pg.ev(INSTALL))
    print('\n' + '=' * 60)
    print('探针已装好。请在**这个浏览器窗口**里：')
    print('  1. 进入 ougen_8 模型')
    print('  2. 拖动分屏线几次')
    print('然后回来告诉我，我执行 --dump 抓数据。')
    print('=' * 60)
    pg.ev("window.__sirenRecording=true")


if __name__ == '__main__':
    main()
