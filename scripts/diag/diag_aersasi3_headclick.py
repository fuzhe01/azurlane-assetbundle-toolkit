#!/usr/bin/env python3
"""S469 定向诊断 aersasi_3 的 headClick 失败：是「探针假设」还是「真缺陷」？

## 已知事实
```
失败模型 : aersasi_3（不在 §461 初始化 Override 的 4 个模型里）
wantName : TouchHead
cand     : ["TouchHead"]      candSrc=__L2_HITALL
want     : ["touch_head"]
played   : "idle"    waited=12000    noAction=true
pill     : "项圈 · ParamNeckZ → 30"
moc3/磁盘: **有 touch_head.motion3.json**（82 个 motion 文件）
```

## 两个待区分的假设
```
H1 探针假设问题：点击点（TouchHead drawable 顶点平均）实际落在**项圈**上
   ⇒ 产品正确地播了项圈动作，探针却期望 touch_head ⇒ 探针假红
H2 产品问题：touch_head 组存在但点击后不播

## 判据
```
① 点击前先读产品「真实四边形」判定（localHit / pill 的当前值）
② 点击后轮询 3 秒，记录 grp 与 pill 的**每一次变化**
   ⇒ 若 pill 变成「部位 TouchHead」且 grp 进了 touch_head ⇒ H2 成立（真缺陷）
   ⇒ 若 pill 是「项圈」且 grp 进 collar/neck 类 ⇒ H1 成立（探针假红）
③ 同时打印曲线表就绪状态（排除 §430 懒加载的影响）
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
MODEL = 'aersasi_3'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_aersasi3_headclick'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's469_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=' + MODEL
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10930', '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10930/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL: CDP')
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    print('[ready] %s %ss' % (ok, secs))
    if not ok:
        ws.close()
        return 3
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 76)
    print('S469 aersasi_3 headClick 定向诊断')
    print('=' * 76)

    print('\n[1] 曲线表就绪状态（排除 §430 懒加载影响）')
    print(' ', ev("(()=>{try{return JSON.stringify({"
           "cnat:(window.__CURVE_NATURE&&window.__CURVE_NATURE.models)?"
           "Object.keys(window.__CURVE_NATURE.models).length:null,"
           "mc:(window.__MOTION_CURVES)?Object.keys(window.__MOTION_CURVES).length:null,"
           "warmDone:window.__l2WarmCurvesDone||0});}catch(e){return 'ERR';}})()", 25))

    print('\n[2] hitArea 清单 + TouchHead 在不在')
    print(' ', ev("""(()=>{try{
      var m=window.__l2ModelRef(); var im=m.internalModel;
      var ha=(im.settings.hitAreas||[]).map(function(a){return a.Name;});
      return JSON.stringify({n:ha.length, list:ha});
    }catch(e){return 'ERR:'+e;}})()""", 25))

    print('\n[3] 点击前：pill 当前值 + 分组数')
    print(' ', ev("""(()=>{try{
      return JSON.stringify({
        pill:(document.getElementById('l2Hit')||{}).textContent||'',
        grp:(window.__l2State&&window.__l2State()&&window.__l2State().grp)||'?'
      });
    }catch(e){return 'ERR:'+e;}})()""", 25))

    print('\n[4] 按探针同款算法算点击点，并问 __L2_HITALL')
    print(' ', ev("""(()=>{try{
      var m=window.__l2ModelRef(); var im=m.internalModel;
      var core=im.coreModel; var wrap=document.getElementById('l2Wrap')||document.querySelector('canvas');
      var first=(im.settings.hitAreas||[])[0];
      var hi=core.getDrawableIndex(first.Id);
      var out={firstName:first.Name, firstId:first.Id, drawableIndex:hi};
      if(hi<0) return JSON.stringify(out);
      var p=core.getDrawableVertexPositions(hi);
      var sx=0,sy=0,n=0;
      for(var k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
      var pvx=sx/n, pvy=sy/n;
      out.pvx=+pvx.toFixed(2); out.pvy=+pvy.toFixed(2); out.nv=n/2;
      out.hitAll=(typeof window.__L2_HITALL==='function')? [...new Set(window.__L2_HITALL(pvx,pvy))] : 'no-hook';
      /* 顶点包围盒，看形状是否分散 */
      var minx=1e9,maxx=-1e9,miny=1e9,maxy=-1e9;
      for(var k2=0;k2+1<p.length;k2+=2){
        if(p[k2]<minx)minx=p[k2]; if(p[k2]>maxx)maxx=p[k2];
        if(p[k2+1]<miny)miny=p[k2+1]; if(p[k2+1]>maxy)maxy=p[k2+1];
      }
      out.bbox=[+minx.toFixed(2),+miny.toFixed(2),+maxx.toFixed(2),+maxy.toFixed(2)];
      out.bboxSize=[+(maxx-minx).toFixed(2),+(maxy-miny).toFixed(2)];
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n[5] 直接问产品：该点 localHit 是谁（真实四边形判定）')
    print(' ', ev("""(()=>{try{
      var m=window.__l2ModelRef(); var im=m.internalModel; var core=im.coreModel;
      var first=(im.settings.hitAreas||[])[0];
      var hi=core.getDrawableIndex(first.Id);
      var p=core.getDrawableVertexPositions(hi);
      var sx=0,sy=0,n=0;
      for(var k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
      var pvx=sx/n, pvy=sy/n;
      var r={};
      r.hasLocalHit=typeof window.__L2_LOCALHIT==='function';
      if(r.hasLocalHit) r.localHit=window.__L2_LOCALHIT(pvx,pvy);
      r.hitAll=(typeof window.__L2_HITALL==='function')? window.__L2_HITALL(pvx,pvy) : 'no-hook';
      return JSON.stringify(r);
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n[6] 真点一次，逐 300ms 记录 grp 与 pill 变化（3 秒）')
    print(' ', ev("""(async()=>{try{
      var m=window.__l2ModelRef(); var im=m.internalModel; var core=im.coreModel;
      var wrap=document.getElementById('l2Wrap')||document.querySelector('canvas');
      var first=(im.settings.hitAreas||[])[0];
      var hi=core.getDrawableIndex(first.Id);
      var p=core.getDrawableVertexPositions(hi);
      var sx=0,sy=0,n=0;
      for(var k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
      var pvx=sx/n, pvy=svy_placeholder;
      function st(){ try{ return {g:(window.__l2State()||{}).grp||'?',
        pill:(document.getElementById('l2Hit')||{}).textContent||''}; }catch(e){ return {g:'?',pill:''}; } }
      var log=[]; var t0=st();
      log.push(['t0', t0.g, t0.pill]);
      var e2={bubbles:true,cancelable:true,pointerId:11,button:0,
              clientX:0, clientY:0};
      try{
        var cvs=wrap.querySelector('canvas')||wrap;
        var r2=cvs.getBoundingClientRect();
        var g=m.toGlobal(new PIXI.Point(pvx*100, -pvy*100));
        e2.clientX=r2.left+g.x; e2.clientY=r2.top+g.y;
      }catch(e){}
      wrap.dispatchEvent(new PointerEvent('pointerdown',e2));
      window.dispatchEvent(new PointerEvent('pointerup',e2));
      for(var i=0;i<10;i++){
        await new Promise(function(r){setTimeout(r,300);});
        var s=st(); log.push(['t'+((i+1)*300), s.g, s.pill]);
      }
      return JSON.stringify(log);
    }catch(e){return 'ERR:'+e;}})()""".replace('svy_placeholder', 'sy/n'), 60))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())