# -*- coding: utf-8 -*-
"""probe_ghost_api.py — 探明页面 coreModel 实际暴露的 API 名（一次性的仪器校准）。

发现：`coreModel.getParameterId(i)` 不存在（TypeError），
与 g19 文档记的 F4（getParameterIndex 返回 -1）是同一类问题——**接口名不能靠记忆**。
本探针只打印原型链上的方法名与几个候选调用的实际返回值。

用法：py -3 scripts/diag/probe_ghost_api.py
"""
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')


def main():
    pg = cdp_helper.open_page('%s/index.html?ship=feiteliekaer_4' % BASE,
                              win=(1400, 1000), tag='gapi')
    try:
        for _ in range(60):
            time.sleep(1)
            if pg.ev("(function(){try{return window.__l2ShipParamOk?'y':'n'}catch(e){return 'n'}})()") == 'y':
                break
        time.sleep(2)

        out = pg.ev(r"""JSON.stringify((function(){try{
          var im=window.__l2ModelRef().internalModel, c=im.coreModel;
          function names(o){ if(!o) return []; var s=[],p=o;
            while(p){ Object.getOwnPropertyNames(p).forEach(function(k){ if(s.indexOf(k)<0)s.push(k); });
              p=Object.getPrototypeOf(p); } return s; }
          var cands={};
          ['getParameterId','getParameterCount','getParameterIndex','getParameterValueById',
           'getParameterValueByIndex','getParameterMinimumValue','getParameterMaximumValue',
           'getParameterDefaultValue','setParameterValueById','setParameterValueByIndex',
           'getDrawableCount','getDrawableId','getDrawableOpacity','getDrawableDynamicFlagIsVisible',
           'setDrawableOpacity','getDrawableVertexPositions','getCanvasWidth'].forEach(function(k){
            cands[k]= (typeof c[k]);
          });
          var probe={};
          try{ probe.paramCount=c.getParameterCount(); }catch(e){ probe.paramCount='ERR '+e; }
          try{ probe.id0 = String(c.getParameterId? c.getParameterId(0): 'no getParameterId'); }catch(e){ probe.id0='ERR '+e; }
          try{ probe.idx_touchdrag28 = (c.getParameterIndex? c.getParameterIndex('touch_drag28') : 'no'); }catch(e){ probe.idx_touchdrag28='ERR '+e; }
          try{ probe.drawableCount=c.getDrawableCount(); }catch(e){ probe.drawableCount='ERR '+e; }
          try{ probe.drawableId0 = (c.getDrawableId? String(c.getDrawableId(0)) : 'no getDrawableId'); }catch(e){ probe.drawableId0='ERR '+e; }
          /* 页面自己的参数表出口 */
          var pageExports={};
          try{ pageExports.rows = (typeof window.__l2Rows); }catch(e){}
          try{ pageExports.dumpAllStr = (typeof window.__l2DumpAllStr); }catch(e){}
          return { types:cands, probe:probe,
                   protoNames: names(Object.getPrototypeOf(c)),
                   ownNames: Object.getOwnPropertyNames(c).slice(0,80),
                   pageExports: pageExports };
        }catch(e){return {err:String(e)}}})())""")
        d = json.loads(out or '{}')
        print(json.dumps(d, ensure_ascii=False, indent=1)[:6000])
    finally:
        pg.close()


if __name__ == '__main__':
    main()
