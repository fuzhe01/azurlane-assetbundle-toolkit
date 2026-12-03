#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对比 SIREN 与我方画廊的分屏机制（同一 CDP、同一仪器口径）。

## 背景
之前所有"我方 drag20 不可达"的结论都是仪器故障（窗口 hidden → rAF 停摆）。
本脚本在**窗口可见、rAF 正常**的前提下，对两边跑完全相同的量测：

  1. 仪器断言：visibilityState==visible 且 1 秒内 rAF>30
  2. 播 idle8，读 Param373
  3. 读 TouchDrag20 的屏幕 bbox
  4. 对 drag20 做 33×33 画布采样三角形点测，给 hitCount
  5. 设 MoveCamera = -1/0/1，读分屏线(ArtMesh858) 的位置变化

用法：
  py -3 scripts/diag/compare_split_parity.py
"""
import json
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')
import websocket

CDP = 'http://127.0.0.1:9222'


def pages():
    return json.load(urllib.request.urlopen(CDP + '/json/list', timeout=5))


class P:
    def __init__(self, url):
        self.ws = websocket.create_connection(url, timeout=20)
        self.n = 0

    def ev(self, expr):
        self.n += 1
        self.ws.send(json.dumps({'id': self.n, 'method': 'Runtime.evaluate',
                                 'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get('id') == self.n:
                res = m.get('result', {})
                if 'exceptionDetails' in res:
                    return 'JSERR ' + str(res['exceptionDetails'].get('text', ''))[:100]
                return res.get('result', {}).get('value')

    def close(self):
        self.ws.close()


# ── 通用量测：不依赖具体实现，只要 core 是 cubism4 ---
PROBE = r"""
(function(){
  try{
    var W=window;
    // 找 core：SIREN 用 __ctx，画廊用 __l2ModelRef
    var core=null, model=null, im=null;
    if(W.__ctx && W.__ctx.model){
      model=W.__ctx.model; im=model.internalModel; core=im.coreModel;
    }else if(W.__l2ModelRef){
      model=W.__l2ModelRef(); im=model.internalModel; core=im.coreModel;
    }
    if(!core) return JSON.stringify({err:'NO_CORE'});

    var out={canvas:[W.__ctx?W.__ctx.app.screen.width:0, W.__ctx?W.__ctx.app.screen.height:0]};
    if(!out.canvas[0]){
      var cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
      var r=cv.getBoundingClientRect(); out.canvas=[Math.round(r.width),Math.round(r.height)];
    }
    function pid(n){ var i=core.getParameterIndex(n); return i<0?-1:i; }
    function pv(n){ var i=pid(n); return i<0?null:+core.getParameterValueByIndex(i).toFixed(3); }
    out.p373 = pv('Param373');
    out.moveCamera = pv('MoveCamera');

    // 屏幕 bbox（用 im.getDrawableVertices + toGlobal，两边同源）
    function bbox(name){
      var idx = core.getDrawableIndex? core.getDrawableIndex(name) : -1;
      if(idx<0) return null;
      var v=im.getDrawableVertices(idx)||[];
      if(!v.length) return null;
      var mn=[1e9,1e9],mx=[-1e9,-1e9];
      for(var j=0;j<v.length;j+=2){
        var g=model.toGlobal({x:v[j],y:v[j+1]});
        mn[0]=Math.min(mn[0],g.x);mn[1]=Math.min(mn[1],g.y);
        mx[0]=Math.max(mx[0],g.x);mx[1]=Math.max(mx[1],g.y);
      }
      return {idx:idx, bbox:[mn.map(Math.round),mx.map(Math.round)]};
    }
    out.splitline = bbox('ArtMesh858');
    out.drag20 = bbox('TouchDrag20');

    // drag20 命中点测（33×33）
    var d20 = out.drag20;
    if(d20){
      var pos=im.getDrawableVertices(d20.idx)||[];
      var ind=core.getDrawableVertexIndices?core.getDrawableVertexIndices(d20.idx):null;
      if(pos.length && ind && ind.length){
        function pit(px,py,ax,ay,bx,by,cx,cy){
          var d1=(px-bx)*(ay-by)-(ax-bx)*(py-by), d2=(px-cx)*(by-cy)-(bx-cx)*(py-cy), d3=(px-ax)*(cy-ay)-(cx-ax)*(py-ay);
          return !((d1<0||d2<0||d3<0)&&(d1>0||d2>0||d3>0));
        }
        var CW=out.canvas[0], CH=out.canvas[1], hits=[], N=32;
        for(var iy=0;iy<=N;iy++)for(var ix=0;ix<=N;ix++){
          var p={x:CW*ix/N, y:CH*iy/N}; model.toModelPosition(p,p);
          for(var t=0;t<ind.length;t+=3){
            var a=ind[t]*2,b=ind[t+1]*2,c=ind[t+2]*2;
            if(pit(p.x,p.y,pos[a],pos[a+1],pos[b],pos[b+1],pos[c],pos[c+1])){
              hits.push([Math.round(CW*ix/N),Math.round(CH*iy/N)]); break;
            }
          }
        }
        out.hitCount = hits.length;
        out.hitsSample = hits.slice(0,4);
      }
    }

    // MoveCamera 对分屏线的影响
    var mi=pid('MoveCamera'), si=core.getDrawableIndex?core.getDrawableIndex('ArtMesh858'):-1;
    if(mi>=0 && si>=0){
      var orig=core.getParameterValueByIndex(mi);
      out.mcEffect=[];
      [-1,0,1].forEach(function(v){
        core.setParameterValueByIndex(mi,v); core.update();
        var vv=im.getDrawableVertices(si)||[];
        var g=vv.length?model.toGlobal({x:vv[0],y:vv[1]}):null;
        out.mcEffect.push({mc:v, x:g?Math.round(g.x):null});
      });
      core.setParameterValueByIndex(mi,orig); core.update();
    }
    return JSON.stringify(out);
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

INSTR = r"""
(function(){
  try{
    var cv=document.querySelector('canvas');
    return JSON.stringify({hidden:document.hidden, vis:document.visibilityState,
      canvas:cv?1:0});
  }catch(e){return String(e)}
})()
"""

RAF = 'window.__t_raf=0;(function l(){window.__t_raf++;requestAnimationFrame(l)})();1'


def measure(p, label):
    print('\n===== %s =====' % label)
    ins = json.loads(p.ev(INSTR) or '{}')
    print('仪器: hidden=%s vis=%s canvas=%s' % (ins.get('hidden'), ins.get('vis'), ins.get('canvas')))
    if ins.get('vis') != 'visible':
        print('❌ 仪器不可用（窗口不可见），结果无效')
        return None
    p.ev(RAF)
    time.sleep(1.0)
    n = int(p.ev('String(window.__t_raf)') or 0)
    print('rAF/秒: %d %s' % (n, 'OK' if n > 30 else '❌ 节流'))
    if n <= 30:
        return None

    d = json.loads(p.ev(PROBE) or '{}')
    if d.get('err'):
        print('❌ 探测失败:', d['err'])
        return None
    print('画布:', d.get('canvas'))
    print('Param373:', d.get('p373'), '  MoveCamera:', d.get('moveCamera'))
    sl = d.get('splitline') or {}
    d20 = d.get('drag20') or {}
    print('分屏线 ArtMesh858:', sl.get('bbox'))
    print('TouchDrag20      :', d20.get('bbox'))
    print('drag20 命中点数  :', d.get('hitCount'), d.get('hitsSample'))
    print('MoveCamera 效果  :', d.get('mcEffect'))
    return d


def main():
    ps = [x for x in pages() if x.get('type') == 'page']
    siren = [x for x in ps if '5180' in x.get('url', '')]
    gal = [x for x in ps if '8777' in x.get('url', '')]
    if not siren or not gal:
        print('需要同时打开 SIREN(5180) 和画廊(8777)。当前:')
        for x in ps:
            print('  ', x.get('url', '')[:80])
        return

    a = measure(P(gal[0]['webSocketDebuggerUrl']), '我方画廊')
    b = measure(P(siren[0]['webSocketDebuggerUrl']), 'SIREN')

    if not a or not b:
        print('\n⚠️ 至少一边仪器不可用，不做结论')
        return

    print('\n===== 差异对照 =====')
    rows = [
        ('Param373', a.get('p373'), b.get('p373')),
        ('MoveCamera', a.get('moveCamera'), b.get('moveCamera')),
        ('drag20 bbox', a.get('drag20', {}).get('bbox'), b.get('drag20', {}).get('bbox')),
        ('drag20 命中数', a.get('hitCount'), b.get('hitCount')),
        ('分屏线 bbox', a.get('splitline', {}).get('bbox'), b.get('splitline', {}).get('bbox')),
    ]
    for name, va, vb in rows:
        flag = '' if va == vb else '  ← 不同'
        print('%-14s 我方=%s  SIREN=%s%s' % (name, va, vb, flag))


if __name__ == '__main__':
    main()