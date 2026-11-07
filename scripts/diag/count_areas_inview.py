#!/usr/bin/env python3
"""S635 数清：44 个判定区里，多少个的 stage 包围盒**真的落在视口内**。

## 关键假设（需验证）
```
TouchDrag1/12/13/14 的 V 坐标在 -461 / -508（模型宽仅 28.6 画布单位）
⇒ stage x = -13786 / -15215 ⇒ **在画布外**
⇒ 视觉上不该有干扰（PIXI 裁剪到 canvas）

但用户报「判定区效果基本都不对」
⇒ 若视口内有 N 个框**位置不对**（例如都挤在一起 / 尺寸离谱），那才是问题
⇒ 必须逐个列出「视口内」的框，并检查它们是否与对应部件对齐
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

    port = 12020
    prof = os.path.join(ROOT, '.diag', 's635_%d' % os.getpid())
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

    # 用产品自己的出口枚举全部「可点击」清单 + 逐个框的 stage 包围盒
    DIAG = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu, sc=mdl.scale.x;
      const W=document.getElementById('l2wrap').clientWidth;
      const H=document.getElementById('l2wrap').clientHeight;
      const ts=(vx,vy)=>[mdl.x+(vx+cux/2)*ppu*sc, mdl.y+(cuy/2-vy)*ppu*sc];
      /* 用产品出口 __L2_HITINFO（同源，不自己复算） */
      const info=(typeof window.__L2_HITINFO==='function')?window.__L2_HITINFO():null;
      if(!info) return 'no-HITINFO';
      const inView=[], outView=[];
      for(const it of info){
        const bb=it.bb||it.box||null;
        if(!bb){ continue; }
        const r=Array.isArray(bb)?{x0:bb[0],y0:bb[1],x1:bb[2],y1:bb[3]}:bb;
        const inv=(r.x1>0&&r.x0<W&&r.y1>0&&r.y0<H);
        (inv?inView:outView).push({n:it.name, bb:[Math.round(r.x0),Math.round(r.y0),
          Math.round(r.x1),Math.round(r.y1)]});
      }
      return JSON.stringify({total:info.length, inViewN:inView.length,
        outViewN:outView.length, W:W, H:H,
        inView:inView, outView:outView.slice(0,10),
        keys:Object.keys(info[0]||{})});
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(DIAG, 30)
    print('\n' + '=' * 88)
    print('S635 判定区在视口内/外的分布')
    print('=' * 88)
    try:
        d = json.loads(r)
    except Exception:
        print('  %s' % str(r)[:400])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    print('  总 %s 个；视口内 **%s**；视口外 %s'
          % (d.get('total'), d.get('inViewN'), d.get('outViewN')))
    print('  视口 %sx%s' % (d.get('W'), d.get('H')))
    print('  HITINFO 字段: %s' % (d.get('keys')))
    print('\n  视口内（这些才是用户看到的）：')
    for it in (d.get('inView') or [])[:24]:
        print('    %-22s bb=%s' % (it.get('n'), it.get('bb')))
    print('\n  视口外（前 10）:')
    for it in (d.get('outView') or [])[:10]:
        print('    %-22s bb=%s' % (it.get('n'), it.get('bb')))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())