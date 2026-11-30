#!/usr/bin/env python3
"""判定：动作曲线对本模型是否整体生效。

方法：拦截 setParameterValueById，统计整次播放中**任何**参数的写入次数与参数名分布。
若写入数为 0 ⇒ 曲线整体没跑；若有很多写入但没有 ParamMouthOpenY ⇒ 该参数被单独排除。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 1000), tag='allparams')
time.sleep(14)

INSTALL = """
(function(){
  try{
    var m = window.__l2ModelRef();
    var c = m.internalModel.coreModel;
    if(c.__ap) return 'already';
    window.__allWrites = {};
    var orig = c.setParameterValueById.bind(c);
    c.setParameterValueById = function(id, v){
      var s = String(id);
      var o = window.__allWrites[s] || (window.__allWrites[s] = {n:0, last:0});
      o.n++; o.last = Number(v).toFixed(3);
      return orig(id, v);
    };
    c.__ap = true;
    return 'installed';
  }catch(e){ return 'ERR ' + e; }
})()
"""
print('install:', pg.ev(INSTALL))
pg.ev("window.__l2play && window.__l2play('touch_idle3')")
time.sleep(2.5)

n = pg.ev("String(Object.keys(window.__allWrites||{}).length)")
print('被写过的参数种类数:', n)
top = json.loads(pg.ev("""JSON.stringify(Object.entries(window.__allWrites||{})
  .sort(function(a,b){return b[1].n-a[1].n}).slice(0,12)
  .map(function(e){return [e[0], e[1].n, e[1].last]}))""") or '[]')
for r in top:
    print('  %-24s n=%-5s last=%s' % (r[0], r[1], r[2]))
mouth = pg.ev("JSON.stringify((window.__allWrites||{})['ParamMouthOpenY']||null)")
print('\nParamMouthOpenY:', mouth)
