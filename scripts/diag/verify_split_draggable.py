#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分屏线可拖：我方画廊 vs SIREN 的端到端对照（仪器先体检）。

## 背景
此前所有"我方 drag20 不可达 / MoveCamera 不动"的结论，
根因都是 **浏览器窗口 hidden → rAF 与 setInterval 被节流 → paramExec.commit 不跑**。
本脚本强制：先断言可见 + rAF 正常，再跑真实拖动，读实际载荷。

## 判据（读载荷，不读标签）
  1. 仪器：visibilityState=visible 且 1.5s 内 rAF>60
  2. idle8 下 Param373 = 9.42
  3. 画布内能扫到 TouchDrag20 命中点
  4. 在该点真实拖动 → MoveCamera 的 core 值变化 > 0.1
  5. MoveCamera 变化 → 分屏线(ArtMesh858) 屏幕 x 位移 > 50px
"""
import json
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')
import websocket

CDP = 'http://127.0.0.1:9222'


class P:
    def __init__(self, url):
        self.ws = websocket.create_connection(url, timeout=25)
        self.n = 0
        self.id = 0

    def cmd(self, m, p=None):
        self.n += 1
        self.ws.send(json.dumps({'id': self.n, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self.n:
                return r.get('result')

    def ev(self, e):
        self.n += 1
        self.ws.send(json.dumps({'id': self.n, 'method': 'Runtime.evaluate',
                                 'params': {'expression': e, 'returnByValue': True}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self.n:
                res = r.get('result', {})
                if 'exceptionDetails' in res:
                    return 'JSERR ' + str(res['exceptionDetails'].get('text', ''))[:120]
                return res.get('result', {}).get('value')

    def close(self):
        self.ws.close()


INSTR = r"""(function(){var cv=document.querySelector('canvas');
return JSON.stringify({hidden:document.hidden,vis:document.visibilityState,canvas:cv?1:0})})()"""

RAF = 'window.__T=0;(function l(){window.__T++;requestAnimationFrame(l)})();1'

# 通用：找 core/model（兼容两边）
CORE = r"""
function getCore(){
  var W=window;
  if(W.__ctx && W.__ctx.model) return {model:W.__ctx.model, im:W.__ctx.model.internalModel,
    core:W.__ctx.model.internalModel.coreModel, tag:'SIREN'};
  if(W.__l2ModelRef){ var m=W.__l2ModelRef();
    return {model:m, im:m.internalModel, core:m.internalModel.coreModel, tag:'GALLERY'}; }
  return null;
}
"""

SCAN_D20 = r"""(function(){
  function getCore(){var W=window;
    if(W.__ctx&&W.__ctx.model)return{model:W.__ctx.model,im:W.__ctx.model.internalModel,core:W.__ctx.model.internalModel.coreModel};
    if(W.__l2ModelRef){var m=W.__l2ModelRef();return{model:m,im:m.internalModel,core:m.internalModel.coreModel};}
    return null;}
  try{
    var g=getCore(); if(!g) return 'NO_CORE';
    var m=g.model, im=g.im, core=g.core;
    var cv=document.querySelector('canvas'), r=cv.getBoundingClientRect();
    var fn=(window.__l2LocalHitAll)?window.__l2LocalHitAll:null;
    // 通用法：对 drag20 三角形做屏幕采样
    var idx=core.getDrawableIndex('TouchDrag20');
    if(idx<0) return 'NO_D20';
    var pos=im.getDrawableVertices(idx), ind=core.getDrawableVertexIndices(idx);
    if(!pos.length||!ind||!ind.length) return 'NO_MESH';
    function pit(px,py,ax,ay,bx,by,cx,cy){
      var d1=(px-bx)*(ay-by)-(ax-bx)*(py-by),d2=(px-cx)*(by-cy)-(bx-cx)*(py-cy),d3=(px-ax)*(cy-ay)-(cx-ax)*(py-ay);
      return !((d1<0||d2<0||d3<0)&&(d1>0||d2>0||d3>0));}
    var W=cv.width, H=cv.height, hits=[], N=28;
    // 用 model 的本地像素 -> 屏幕
    for(var iy=0;iy<=N;iy++)for(var ix=0;ix<=N;ix++){
      var sx=r.width*ix/N, sy=r.height*iy/N;
      var p={x:sx, y:sy};
      // 屏幕 -> 模型本地：用 toModelPosition（把点变换到 model 局部）
      m.toModelPosition(p,p);
      for(var t=0;t<ind.length;t+=3){
        var a=ind[t]*2,b=ind[t+1]*2,c=ind[t+2]*2;
        if(pit(p.x,p.y,pos[a],pos[a+1],pos[b],pos[b+1],pos[c],pos[c+1])){
          hits.push([Math.round(r.left+sx), Math.round(r.top+sy), Math.round(sx), Math.round(sy)]); break;}
      }
    }
    return JSON.stringify({n:hits.length, pts:hits.slice(0,3),
      rect:[Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)]});
  }catch(e){return 'ERR '+e}
})()"""

READ = r"""(function(){
  function getCore(){var W=window;
    if(W.__ctx&&W.__ctx.model)return{model:W.__ctx.model,im:W.__ctx.model.internalModel,core:W.__ctx.model.internalModel.coreModel};
    if(W.__l2ModelRef){var m=W.__l2ModelRef();return{model:m,im:m.internalModel,core:m.internalModel.coreModel};}
    return null;}
  try{
    var g=getCore(); var core=g.core, m=g.model, im=g.im;
    function pv(n){var i=core.getParameterIndex(n);return i<0?null:+core.getParameterValueByIndex(i).toFixed(3)}
    var si=core.getDrawableIndex('ArtMesh858');
    var sx=null;
    if(si>=0){var v=im.getDrawableVertices(si)||[];
      if(v.length){var pt=m.toGlobal({x:v[0],y:v[1]}); sx=Math.round(pt.x);}}
    return JSON.stringify({p373:pv('Param373'), mc:pv('MoveCamera'), splitX:sx});
  }catch(e){return 'ERR '+e}
})()"""


def win32_foreground():
    """把带 edge_cdp 的 Edge 窗口强制置前（Page.bringToFront 只在窗口已前台时有效）。"""
    import subprocess
    ps = r'''
Add-Type @"
using System; using System.Runtime.InteropServices;
public class WF {
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
"@
$ps = Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" | Where-Object { $_.CommandLine -match 'edge_cdp' }
foreach ($pr in $ps) {
  $p = Get-Process -Id $pr.ProcessId -ErrorAction SilentlyContinue
  if ($p -and $p.MainWindowHandle -ne 0 -and $p.MainWindowTitle) {
    [WF]::ShowWindow($p.MainWindowHandle, 9) | Out-Null
    [WF]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
  }
}
'''
    subprocess.run(['pwsh', '-NoProfile', '-Command', ps], capture_output=True, timeout=30)
    time.sleep(1.5)


def prep(p, label):
    print('\n===== %s =====' % label)
    win32_foreground()          # 先把窗口拉回前台
    p.cmd('Page.bringToFront')  # 再激活该标签页
    time.sleep(1.5)
    ins = json.loads(p.ev(INSTR) or '{}')
    if ins.get('vis') != 'visible':
        print('❌ 窗口不可见（%s），仪器不可用' % ins.get('vis'))
        return False
    p.ev(RAF)
    time.sleep(1.5)
    n = int(p.ev('String(window.__T)') or 0)
    print('仪器: vis=%s rAF/1.5s=%d %s' % (ins.get('vis'), n, 'OK' if n > 60 else '❌节流'))
    return n > 60


def play_idle8(p):
    return p.ev(r"""(function(){
      function getCore(){var W=window;
        if(W.__ctx&&W.__ctx.model)return{model:W.__ctx.model};
        if(W.__l2ModelRef)return{model:W.__l2ModelRef()};
        return null;}
      try{
        var g=getCore(), m=g.model, mm=m.internalModel.motionManager;
        var a=(mm.definitions||{}).idle||[];
        for(var i=0;i<a.length;i++){
          if(String(a[i].File||'').indexOf('idle8')>=0){
            m.motion('idle', i, 3); return 'ok idx='+i;
          }
        }
        return 'not found';
      }catch(e){return 'ERR '+e}
    })()""")


def measure(name):
    pages = json.load(urllib.request.urlopen(CDP + '/json/list', timeout=5))
    key = '8777' if name == 'gallery' else '5180'
    tg = [x for x in pages if x.get('type') == 'page' and key in x.get('url', '')]
    if not tg:
        print('找不到页面:', name)
        return None
    p = P(tg[0]['webSocketDebuggerUrl'])
    label = '我方画廊' if name == 'gallery' else 'SIREN'
    if not prep(p, label):
        p.close()
        return None

    print('播 idle8:', play_idle8(p))
    time.sleep(2.0)
    before = json.loads(p.ev(READ) or '{}')
    print('状态:', before)

    sc = json.loads(p.ev(SCAN_D20) or '{}')
    print('drag20 扫描:', sc.get('n'), '点', sc.get('pts'))

    result = {'name': label, 'before': before, 'scan': sc, 'ok': False}
    if not sc.get('n'):
        print('❌ 扫不到 drag20 命中点')
        p.close()
        return result

    px, py = sc['pts'][0][0], sc['pts'][0][1]
    print('在 (%d,%d) 真实拖动 150px' % (px, py))
    p.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': px, 'y': py,
                                       'button': 'left', 'buttons': 1, 'clickCount': 1})
    time.sleep(0.25)
    for i in range(1, 7):
        p.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': px + i * 25, 'y': py,
                                           'button': 'left', 'buttons': 1})
        time.sleep(0.14)
    after = json.loads(p.ev(READ) or '{}')
    p.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': px + 150, 'y': py,
                                       'button': 'left', 'buttons': 0, 'clickCount': 1})
    time.sleep(0.4)
    final = json.loads(p.ev(READ) or '{}')
    print('拖动中:', after)
    print('松手后:', final)

    dmc = abs((after.get('mc') or 0) - (before.get('mc') or 0))
    dsx = abs((final.get('splitX') or 0) - (before.get('splitX') or 0))
    print('MoveCamera 变化: %.3f  分屏线位移: %d px' % (dmc, dsx))
    result.update({'after': after, 'final': final, 'dmc': dmc, 'dsx': dsx,
                   'ok': dmc > 0.1 and dsx > 50})
    p.close()
    return result


def main():
    g = measure('gallery')
    time.sleep(1)
    s = measure('siren')

    print('\n' + '=' * 56)
    print('===== 结论 =====')
    for r in (g, s):
        if not r:
            print('%s: 仪器不可用' % ('我方' if r is g else 'SIREN'))
        elif r.get('ok'):
            print('%s: ✅ 可拖（MoveCamera Δ%.2f，分屏线位移 %dpx）'
                  % (r['name'], r['dmc'], r['dsx']))
        else:
            print('%s: ❌ 不达标（scan=%s dmc=%.2f dsx=%s）'
                  % (r['name'], r.get('scan', {}).get('n'), r.get('dmc', 0), r.get('dsx')))

    with open('.diag/split_parity_result.json', 'w', encoding='utf-8') as f:
        json.dump({'gallery': g, 'siren': s}, f, ensure_ascii=False, indent=1)
    print('\n已写: .diag/split_parity_result.json')


if __name__ == '__main__':
    main()