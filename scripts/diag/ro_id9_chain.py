#!/usr/bin/env python3
"""只读：idle9 下命中 ShoseOff 但参数不变 —— 查 onUp 卡在哪一环。

## 已知
```
定位点 (1070,424) → __costumeHit 返回 ShoseOff  ✅ 几何正常
真实点击后 ShoseOff 始终 0                     ❌ 没写进
```
## 可疑
1. `stateFind('TouchDrag17')` 命中 ⇒ 走 `toggleState`，其 `_tw` 需要 `_com.active`
2. `_flagOn` 在 idle9 下算成 false ⇒ `_com.active=false` ⇒ `_tw` 不写
3. 四态机拦了

## 判据（commit 内采样 + 逐环读内部量）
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'id9c')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ro_id9_chain'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle9')
    ap.add_argument('--port', type=int, default=10162)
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

    def ev(expr, t=60):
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
                    return '__EXC:' + str(det.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'{a.pose} 下点击 ShoseOff 为何不写（{a.model}）')
    print('=' * 94)

    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(3.0)

    print(f'\n【① 该区在不在 STOGS（走 toggleState 还是 costumeToggle）】')
    v1 = ev("""(()=>{
      const d=window.__l2TwDbg? window.__l2TwDbg('ShoseOff') : null;
      return JSON.stringify({inStogs: !!d, dbg:d});
    })()""", 25)
    print(f'  {v1}')

    print(f'\n【② `_com` 与 `_com.active`（我 §255 加的）】')
    v2 = ev("""(()=>{
      // _com 是闭包内变量，读不到；改读 __l2TwDbg 的 hasTw
      const d=window.__l2TwDbg? window.__l2TwDbg('ShoseOff'):null;
      const c=window.__l2ModelRef().internalModel.coreModel;
      const ix=c.getParameterIndex('ShoseOff');
      return JSON.stringify({dbg:d, cur:+c.getParameterValueByIndex(ix)});
    })()""", 25)
    print(f'  {v2}')

    print(f'\n【③ 该点的 stateFind / costumeHit 各是什么】')
    v3 = ev("""(()=>{
      const h=window.__costumeHit? window.__costumeHit(1070,424):null;
      const lh=window.__l2LocalHitAll? window.__l2LocalHitAll(1070,424):null;
      const am=window.__l2ActionFor? window.__l2ActionFor('TouchDrag17'):null;
      return JSON.stringify({costume: h? (h.id||h):null,
        locals: lh? lh.map(o=>o.name):null,
        actionFor_17: am});
    })()""", 30)
    print(f'  {str(v3)[:500]}')

    print(f'\n【④ 直接调 costumeToggle（对照，绕开 onUp）】')
    ev("(()=>{ try{ window.__costumeToggle('ShoseOff'); }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    v4 = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const ix=c.getParameterIndex('ShoseOff');
      return JSON.stringify({v:+c.getParameterValueByIndex(ix)});
    })()""", 25)
    print(f'  值: {v4}')

    print(f'\n【⑤ 真实点击 + commit 内采样】')
    ev("(()=>{ window.__l2CommitWatch=new Set(['ShoseOff']); window.__l2CommitLast=null; return 1; })()", 20)
    ev("""(()=>{
      const wrap=document.getElementById('l2wrap');
      const mk=(tp)=>new PointerEvent(tp, {bubbles:true,cancelable:true,
        clientX:1070, clientY:424, pointerId:1, pointerType:'mouse',
        button:0, buttons:(tp==='pointerup'?0:1)});
      wrap.dispatchEvent(mk('pointerdown'));
      try{ window.dispatchEvent(new PointerEvent('pointerup', {bubbles:true,
        clientX:1070, clientY:424, pointerId:1, button:0})); }catch(e){}
      return 1;
    })()""", 30)
    for i in range(3):
        time.sleep(0.35)
        print(f'  +{(i+1)*350}ms commit={ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · ① inStogs=true ⇒ 走 toggleState
  · ④ costumeToggle 能改 ⇒ 写入链本身没问题 ⇒ 问题在 onUp 的分支选择或被拦
  · ⑤ commit 无记录 ⇒ 这次点击根本没触发写入''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
