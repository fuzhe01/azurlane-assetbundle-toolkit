#!/usr/bin/env python3
"""探针：拦截 coreModel.setParameterValueById，抓嘴部参数的真实写入来源。

目的：判断 touch_idle3 的 ParamMouthOpenY 到底有没有被动作曲线写进来，
以及是谁把它压成 0。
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
                          win=(1400, 1000), tag='writehook')
time.sleep(14)

INSTALL = """
(function(){
  try{
    var m = window.__l2ModelRef();
    var c = m.internalModel.coreModel;
    if(c.__pw) return 'already';
    window.__mouthWrites = [];
    var orig = c.setParameterValueById.bind(c);
    c.setParameterValueById = function(id, v){
      var s = String(id);
      if(s.indexOf('MouthOpen') >= 0 && window.__mouthWrites.length < 400){
        var st = '';
        try{ st = (new Error()).stack.split('\\n').slice(1,3).join(' | '); }catch(e){}
        window.__mouthWrites.push([s, Number(v).toFixed(3), st.slice(0,160)]);
      }
      return orig(id, v);
    };
    c.__pw = true;
    return 'installed';
  }catch(e){ return 'ERR ' + e; }
})()
"""

print('install:', pg.ev(INSTALL))
pg.ev("window.__l2play && window.__l2play('touch_idle3')")
time.sleep(2.5)

n = pg.ev("String((window.__mouthWrites||[]).length)")
print('Mouth 写入记录数:', n)
rows = json.loads(pg.ev("JSON.stringify((window.__mouthWrites||[]).slice(0,6))") or '[]')
for r in rows:
    print('  %-20s %-8s %s' % (r[0], r[1], r[2][:110] if len(r) > 2 else ''))
if int(n or 0) == 0:
    print('\n⇒ 无人写 MouthOpen：动作曲线也没写 ⇒ 曲线在该参数上没生效')
