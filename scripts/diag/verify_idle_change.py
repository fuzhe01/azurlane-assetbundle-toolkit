#!/usr/bin/env python3
"""验收 `changeIdleIndex`（真源 `live2d.lua:1206-1224`）的两处补语义。

## 真源要点
```
idle_change = (idleIndex ~= slot1)     -- 变体号真的变了才 true
onListenerHandle(ON_ACTION_CHANGE_IDLE, {idle, idle_change})
updateDragsSateData()                  -- 重新装载门控
```
## 判据（三条）
```
① 切到**不同**待机组：`__l2IdleChange.idle_change === true`
② 切到**同一**待机组再播：`idle_change === false`（不该重复触发 type=3 的 state_sets）
③ 切换时门控随之重装（`__l2GateDbg()` 反映新组的 enable/ignore）
```
"""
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
PREF = os.path.join(ROOT, '.diag', 'idlechg')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_idle_change'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10196)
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 90)
    print(f'验收 changeIdleIndex（{a.model}）')
    print('=' * 90)

    for pose, want in (('idle', True), ('idle9', True), ('idle9', False), ('idle5', True)):
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 25)
        time.sleep(1.4)
        r = ev("""(()=>{
          try{
            return JSON.stringify({
              idleChange: window.__l2IdleChange||null,
              gate: (window.__l2GateDbg? window.__l2GateDbg() : null),
              cg: (window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||''
            });
          }catch(e){ return JSON.stringify({err:''+e}); }
        })()""", 25)
        print(f'\n  播 {pose}（期望 idle_change={want}）:')
        print(f'    {r}')

    print('\n' + '=' * 90)
    print('【④ `__l2GateDbg` 出口形态】（此前是 IIFE 对象，外部调用报 is not a function）')
    gd = ev("""(()=>{
      try{
        const t=typeof window.__l2GateDbg;
        let callable=false, snap=null;
        if(t==='function'){ callable=true; try{ snap=window.__l2GateDbg(); }catch(e){} }
        return JSON.stringify({type:t, callable, snap});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {gd}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · `__l2IdleChange` 必须存在且含 {idle, idle_change, from, to}
  · 切到不同待机组 ⇒ idle_change = true
  · 同一组再播一次 ⇒ idle_change = false（不该重复触发 type=3 的 state_sets）
  · `__l2GateDbg` 必须是 **function**（旧版是 IIFE 对象，外部调用直接 TypeError）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
