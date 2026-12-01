#!/usr/bin/env python3
"""实测 SIREN：在画布按下时 machineZonesAt 返回什么 zone。

方法：CDP 连 SIREN → 打开 ougen_8 → 在画布内多点派发 pointerdown，
记录 orch.machinesForZone / zoneOrder 的判定结果，找出"哪个 zone 真的能被命中"。

同时验证：touch_drag20 是否在任何画布点被命中。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper
from siren_debug import FIND_APP, SELECT, FIND_CTX

BASE = 'http://127.0.0.1:5180/'

# 在页面里装一个探针：劫持 orch.onDown，记录每次被调的 zone
HOOK = r"""
(function(){
  try{
    var ctx=window.__sirenCtx;
    if(!ctx||!ctx.orch) return JSON.stringify({err:'NO_ORCH'});
    if(window.__zoneLog) return JSON.stringify({already:true, n:window.__zoneLog.length});
    window.__zoneLog=[];
    var orch=ctx.orch;
    var origOnDown=orch.onDown.bind(orch);
    orch.onDown=function(zone,pos){
      try{ window.__zoneLog.push({zone:String(zone||''), pos:{x:Math.round(pos.x),y:Math.round(pos.y)}}); }catch(e){}
      return origOnDown(zone,pos);
    };
    // 同时暴露 machineZonesAt 的等价查询（用 orch + hitTest 手算不可行，改记录 onDown）
    return JSON.stringify({ok:true, machines:orch.machines?orch.machines.length:null});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

# 画布内多点派发 pointerdown/up，看每次触发哪个 zone
SWEEP = r"""
(function(){
  try{
    var ctx=window.__sirenCtx;
    var cv=ctx.view || document.querySelector('canvas');
    if(!cv) return JSON.stringify({err:'NO_CANVAS'});
    var r=cv.getBoundingClientRect();
    window.__zoneLog=[];
    var fired=0;
    for(var yy=0.1; yy<0.95; yy+=0.12){
      for(var xx=0.1; xx<0.95; xx+=0.12){
        var cx=r.left+r.width*xx, cy=r.top+r.height*yy;
        try{
          cv.dispatchEvent(new PointerEvent('pointerdown',{clientX:cx,clientY:cy,pointerId:1,button:0,bubbles:true}));
          cv.dispatchEvent(new PointerEvent('pointerup',{clientX:cx,clientY:cy,pointerId:1,button:0,bubbles:true}));
          fired++;
        }catch(e){}
      }
    }
    return JSON.stringify({fired:fired, log:window.__zoneLog.slice(0,40), total:window.__zoneLog.length});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""


def main():
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',
                              win=(1280, 800), tag='zones')
    pg.cmd('Page.enable')
    pg.cmd('Page.navigate', {'url': BASE})
    time.sleep(10)
    print('页面:', pg.ev('document.title'))

    print('App:', pg.ev(FIND_APP))
    print('选 ougen_8:', pg.ev(SELECT % {'name': json.dumps('ougen_8')}))
    time.sleep(6)
    print('ctx:', pg.ev(FIND_CTX))
    print('装 hook:', pg.ev(HOOK))

    print('\n=== 画布内多点 sweep（看命中哪些 zone）===')
    r = json.loads(pg.ev(SWEEP) or '{}')
    if r.get('err'):
        print('ERR:', r['err'])
        return
    print('派发点数:', r.get('fired'), ' onDown 触发数:', r.get('total'))
    zones = {}
    for it in (r.get('log') or []):
        z = it.get('zone', '')
        zones[z] = zones.get(z, 0) + 1
    print('命中的 zone 统计:')
    for z, n in sorted(zones.items(), key=lambda x: -x[1]):
        print('  %-24s %d 次' % (z, n))

    print('\ntouch_drag20 是否被命中:', 'touch_drag20' in zones)


if __name__ == '__main__':
    main()