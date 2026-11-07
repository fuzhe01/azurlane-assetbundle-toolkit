#!/usr/bin/env python3
"""S634 截图取证：ougen_8 判定区可视化是否与模型对齐。

## 为什么必须看图
```
语义链路已读全，看起来是对的：
  ① geomOf 读 core.getDrawableVertexPositions(ha.idx) 的原始 V 坐标
  ② ptsOf 用 toStage 转 stage 像素
  ③ toStage 公式与另一处（L12775）**完全一致**
  ④ ptsOf 的环序 [0,1,3,2] 与命中判定同语义
⇒ 但用户报「判定区效果基本都不对」⇒ 必然是**几何/视觉层**的问题
   ⇒ 必须看图，不能靠推理（本轮已证明推理会错）
```

## 看图预算（AGENTS.md 硬约束）
```
① 先压后看：≤200 KB、最长边 ≤1024
② 只截关键区域
③ 一次一张
④ 看完立刻写结论
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'ougen_8'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j
    import base64

    port = 12000
    prof = os.path.join(ROOT, '.diag', 's634_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1280,900',
                      '--disable-background-timer-throttling',
                      URL + '?ship=' + MODEL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=200)
    print('[ready] %s' % ok)
    for _ in range(100):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    # 打开判定区
    print('\n  打开判定区:', ev(
        "(()=>{try{var b=document.getElementById('l2AreasBtn');"
        "if(!b) return 'no-btn';"
        "if(!b.classList.contains('on')) b.click();"
        "return b.className;}catch(e){return 'ERR';}})()", 25))
    time.sleep(2.5)

    # 诊断：几个判定区在 stage 坐标下的包围盒 vs 模型包围盒
    DIAG = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu, sc=mdl.scale.x;
      const ts=(vx,vy)=>[mdl.x+(vx+cux/2)*ppu*sc, mdl.y+(cuy/2-vy)*ppu*sc];
      const hitAreas=(im.settings.hitAreas||[]).map(a=>{
        let idx=-1; try{idx=core.getDrawableIndex(a.Id);}catch(e){}
        return idx<0?null:{name:a.Name, idx:idx};
      }).filter(Boolean);
      const out=[];
      for(const ha of hitAreas.slice(0,8)){
        const p=core.getDrawableVertexPositions(ha.idx);
        if(!p||!p.length){ out.push({n:ha.name, err:'no-pos'}); continue; }
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let k=0;k+1<p.length;k+=2){
          const s=ts(p[k],p[k+1]);
          if(s[0]<x0)x0=s[0]; if(s[0]>x1)x1=s[0];
          if(s[1]<y0)y0=s[1]; if(s[1]>y1)y1=s[1];
        }
        out.push({n:ha.name, idx:ha.idx,
                  st:[Math.round(x0),Math.round(y0),Math.round(x1),Math.round(y1)],
                  vRaw:[+p[0].toFixed(1),+p[1].toFixed(1)]});
      }
      /* 模型自身在 stage 的包围盒 */
      let mb=null;
      try{ const b=mdl.getBounds(); mb=[Math.round(b.x),Math.round(b.y),
            Math.round(b.x+b.width),Math.round(b.y+b.height)]; }catch(e){}
      return JSON.stringify({mdlXY:[Math.round(mdl.x),Math.round(mdl.y)],
        ppu:ppu, sc:+sc.toFixed(4), cux:+cux.toFixed(1), cuy:+cuy.toFixed(1),
        wrap:[document.getElementById('l2wrap').clientWidth,
              document.getElementById('l2wrap').clientHeight],
        mdlBounds:mb, areas:out});
    }catch(e){return 'ERR:'+e.message;}})()"""
    d = ev(DIAG, 30)
    print('\n[诊断] %s' % d)

    # 截图
    shot = ev("(()=>{try{return 1;}catch(e){return 0;}})()", 10)
    r = cmd = None
    mid[0] += 1
    ws.send(_j.dumps({'id': mid[0], 'method': 'Page.captureScreenshot',
                      'params': {'format': 'png'}}))
    png = None
    end = time.time() + 120
    while time.time() < end:
        m = _j.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = m.get('result', {})
            png = r.get('data')
            break
    if png:
        p = os.path.join(ROOT, '.diag', 's634_areas_ougen8.png')
        io_open(p, base64.b64decode(png))
        print('\n  截图已存: %s' % p)
    else:
        print('\n  截图失败')

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


def io_open(p, data):
    import io as _io
    with _io.open(p, 'wb') as f:
        f.write(data)


if __name__ == '__main__':
    sys.exit(main())