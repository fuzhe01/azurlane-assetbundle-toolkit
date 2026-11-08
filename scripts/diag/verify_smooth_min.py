#!/usr/bin/env python3
"""S720 最小端到端验证（不做密集采样，避免页面卡死）。

## 为什么（S719 两次超时）
```
用 setTimeout 密集采样（25ms × 2.4s）+ 每帧 put ⇒ CDP 求值排队 ⇒ websocket 超时
⇒ 改为：**最小验证**——只回答两个问题
   ① apply=true 时，core 值是否被平滑值替代（读 __l2SmoothApplied 计数）
   ② 页面是否仍健康（能正常响应）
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

    port = 13660
    prof = os.path.join(ROOT, '.diag', 's720_%d' % os.getpid())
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
                ws = websocket.create_connection(tt[0], timeout=120, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def ev(expr, t=90):
        mid[0] += 1
        try:
            ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                              'params': {'expression': expr, 'returnByValue': True,
                                         'awaitPromise': True}}))
        except Exception as e:
            return 'SEND_ERR:' + str(e)[:80]
        end = time.time() + t
        while time.time() < end:
            try:
                m = _j.loads(ws.recv())
            except Exception as e:
                return 'RECV_ERR:' + str(e)[:80]
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:160]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 92)
    print('S720 最小端到端验证')
    print('=' * 92)

    print('\n[① 页面健康]')
    print('  core:', ev("(()=>{try{return window.__l2CoreRef()?'ok':'null';}catch(e){return 'ERR';}})()", 20))
    print('  l2wrap:', ev("(()=>{var e=document.getElementById('l2wrap');"
          "return e?'EXISTS '+e.clientWidth+'x'+e.clientHeight:'NULL';})()", 20))

    print('\n[② 清计数 + 启用 apply + 一次 put]')
    print('  ', ev("""(()=>{try{
      window.__l2SmoothCfg={on:true, apply:true, params:{'Stock2':1}};
      window.__l2SmoothDurOverride={'Stock2':1500};
      window.__l2SmoothReset&&window.__l2SmoothReset();
      window.__l2SmoothShadow={};
      window.__l2SmoothApplied={};
      window.__l2SmoothPinSkip={};
      const f=window.__l2ParamExecPut;
      f('Stock2',0);
      return 'reset-ok';
    }catch(e){return 'ERR:'+e.message;}})()""", 30))

    # 等 1 秒（让产品每帧的 put 驱动平滑层）
    print('  等 1.2s（产品每帧自己 put Stock2，驱动平滑）...')
    time.sleep(1.2)

    print('\n[③ 计数（apply 是否生效）]')
    print('  applied:', ev("(()=>{try{return JSON.stringify(window.__l2SmoothApplied||{});}"
          "catch(e){return 'ERR';}})()", 25))
    print('  pinSkip:', ev("(()=>{try{return JSON.stringify(window.__l2SmoothPinSkip||{});}"
          "catch(e){return 'ERR';}})()", 25))
    print('  shadow :', ev("(()=>{try{return JSON.stringify(window.__l2SmoothShadow||{});}"
          "catch(e){return 'ERR';}})()", 25))

    print('\n[④ 关掉 apply，恢复默认（不留副作用）]')
    print('  ', ev("""(()=>{try{
      window.__l2SmoothCfg={on:false, apply:false};
      window.__l2SmoothDurOverride=null;
      window.__l2SmoothReset&&window.__l2SmoothReset();
      return 'cleared';
    }catch(e){return 'ERR';}})()""", 25))

    print('\n[⑤ 页面仍健康]')
    print('  core:', ev("(()=>{try{return window.__l2CoreRef()?'ok':'null';}catch(e){return 'ERR';}})()", 20))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())