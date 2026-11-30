#!/usr/bin/env python3
"""查 touch_idle3 的 motion 对象为什么没写 ParamMouthOpenY。

三个观测点：
  ① motion.settings.url 确认是哪个模型
  ② motionManager.lipSyncIds / eyeBlinkIds 是否还含 mouth
  ③ 手动 loadMotion 后看 motion 实例的 effectIds，以及曲线列表里有没有 mouth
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
                          win=(1400, 1000), tag='effids')
time.sleep(18)

P = """
(async function(){
  try{
    var m = window.__l2ModelRef();
    var mm = m.internalModel.motionManager;
    var out = {};
    out.url = mm.settings.url;
    out.lipSyncIds = mm.lipSyncIds;
    out.eyeBlinkIds = mm.eyeBlinkIds;
    var def = (mm.definitions||{})['touch_idle3'];
    out.defFound = !!def;
    if(def){
      var mo = await mm.loadMotion(def[0]);
      out.effectIds = mo.effectIds || null;
      try{ out.hasMouthCurve = !!(mo._model3Json === undefined); }catch(e){}
      // 尝试从 motion 内部读曲线 id 列表
      var ids = [];
      try{
        var c = mo._curves || mo.curves || null;
        if(c && c.length){ for(var i=0;i<Math.min(c.length,5);i++) ids.push(c[i].id||c[i].Id||'?'); }
        out.curveCount = c ? c.length : null;
      }catch(e){ out.curveErr = String(e).slice(0,60); }
      out.sampleIds = ids;
    }
    return JSON.stringify(out);
  }catch(e){ return 'ERR ' + e; }
})()
"""
print(pg.ev(P)[:1200])
