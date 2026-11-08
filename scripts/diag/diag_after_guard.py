#!/usr/bin/env python3
"""S705 排查：加了 error guard 后点击 0 个（视口内无区）。

## 现象（S704 后）
```
click_fresh_coords: 视口内并点击了 **0** 个
⇒ 之前是 10~11 个
⇒ 我的护栏改动疑似破坏了模型装配/渲染
```

## 排查顺序
```
① 读新加的 __l2ErrLog（正好用上）
② 看模型是否真的加载（l2State.app.stage.children[0] 是否存在）
③ 看 hitAreas 数量（之前 44）
④ 看控制台报错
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

    port = 13400
    prof = os.path.join(ROOT, '.diag', 's705_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
                      URL + '?ship=' + MODEL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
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
    logs = []

    def ev(expr, t=180):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('method') == 'Runtime.consoleAPICalled':
                try:
                    logs.append(' '.join(
                        str(a.get('value')) for a in
                        (m['params'].get('args') or [])))
                except Exception:
                    pass
                continue
            if m.get('method') == 'Runtime.exceptionThrown':
                try:
                    logs.append('EXC ' + str(
                        (m['params'].get('exceptionDetails') or {}).get('text')))
                except Exception:
                    pass
                continue
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    ev("1", 10)
    ws.send(_j.dumps({'id': 99999, 'method': 'Runtime.enable'}))
    time.sleep(0.5)

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 92)
    print('S705 排查')
    print('=' * 92)
    print('\n[① __l2ErrLog]')
    print('  ', str(ev("(()=>{try{return JSON.stringify("
          "(window.__l2ErrLog||[]).slice(-8));}catch(e){return 'ERR';}})()", 25))[:900])

    print('\n[② 模型是否加载]')
    print('  l2State 存在:', ev("typeof l2State!=='undefined' && !!l2State", 20))
    print('  stage.children[0]:', ev("(()=>{try{return String(!!(l2State&&l2State.app&&"
          "l2State.app.stage.children[0]));}catch(e){return 'ERR';}})()", 20))
    print('  __l2CoreRef:', ev("(()=>{try{var c=window.__l2CoreRef&&window.__l2CoreRef();"
          "return c?'has-core':'null';}catch(e){return 'ERR';}})()", 20))

    print('\n[③ hitAreas 数量]')
    print('  ', ev("""(()=>{try{
      const im=l2State.app.stage.children[0].internalModel;
      return String((im.settings.hitAreas||[]).length);
    }catch(e){return 'ERR:'+e.message;}})()""", 25))

    print('\n[④ 包了监听器的出口是否存在]')
    for nm in ('__l2ErrRec', '__l2WrappedUp'):
        print('  %-18s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))

    print('\n[⑤ 视口内区数（复刻探针公式）]')
    print('  ', ev("""(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      let n=0, tot=0;
      for(const a of (im.settings.hitAreas||[])){
        const idx=core.getDrawableIndex(a.Id);
        if(idx<0) continue;
        const p=core.getDrawableVertexPositions(idx);
        if(!p||!p.length) continue;
        let sx=0,sy=0,nn=0;
        for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; nn++; }
        const g=mdl.toGlobal(new PIXI.Point((sx/nn+cux/2)*ppu,(cuy/2-sy/nn)*ppu));
        tot++;
        if(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height) n++;
      }
      return JSON.stringify({inView:n, total:tot});
    }catch(e){return 'ERR:'+e.message;}})()""", 30))

    if logs:
        print('\n[⑥ 控制台/异常]')
        for l in logs[-12:]:
            print('  %s' % str(l)[:150])

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())