#!/usr/bin/env python3
"""单测 `__l2ApplyStopDrag` 出口本身（绕开 play 的 try 包裹）。"""
import argparse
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
PREF = os.path.join(ROOT, '.diag', 'sdunit')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='wuzang_3')
    ap.add_argument('--port', type=int, default=10312)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:300]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 84)
    print('单测 __l2ApplyStopDrag')
    print('=' * 84)
    print(f'  typeof __l2ApplyStopDrag : {ev("(()=>typeof window.__l2ApplyStopDrag)()", 20)}')
    print(f'  typeof __l2DragInject    : {ev("(()=>typeof window.__l2DragInject)()", 20)}')
    print(f'  typeof __l2DragState     : {ev("(()=>typeof window.__l2DragState)()", 20)}')

    print('\n【注入 → 直接调出口（不经 play）】')
    r = ev("""(()=>{
      try{
        window.__l2StopDragApplied=0;
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.kind==='drag'&&x.draw);
        const inj=window.__l2DragInject(h? String(h.draw):null);
        const before=window.__l2DragState();
        /* 直接调出口，绕过 play() */
        const ret=window.__l2ApplyStopDrag('touch_idle1');
        const after=window.__l2DragState();
        return JSON.stringify({inj, before, ret, after,
          count:window.__l2StopDragApplied||0});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r}')

    print('\n【对照：不注入直接调出口 ⇒ 应什么都不做】')
    ev("(()=>{ window.__l2DragClear(); window.__l2StopDragApplied=0; return 1; })()", 20)
    r2 = ev("""(()=>{
      try{
        const ret=window.__l2ApplyStopDrag('touch_idle1');
        return JSON.stringify({ret, count:window.__l2StopDragApplied||0});
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    print(f'  {r2}')

    print('\n【经 play() 调用】')
    JS_PLAY = """(()=>{
      try{
        window.__l2DragClear(); window.__l2StopDragApplied=0;
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.kind==='drag'&&x.draw);
        window.__l2DragInject(h? String(h.draw):null);
        const b=window.__l2DragState();
        const pv=window.__l2play('touch_idle1');
        const a=window.__l2DragState();
        return JSON.stringify({playReturned:pv, before:b, after:a,
          count:window.__l2StopDragApplied||0});
      }catch(e){ return 'ERR:'+e; }
    })()"""
    r3 = ev(JS_PLAY, 30)
    print(f'  {r3}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
