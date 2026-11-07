#!/usr/bin/env python3
"""终极诊断：`armIdleAutoTimer` 到底有没有被定义、被谁挡住。

## 停止猜测，直接测
```
① 页面源码里搜 `armIdleAutoTimer` 出现几次（用 fetch 读 index.html）
② 在页面 eval 里测 `typeof armIdleAutoTimer`（若在同一作用域暴露的话测不到，
   但可以测 `window.__l2ArmIdleAuto` 与 `window.__l2IdleAutoState`）
③ 关键：**给 `renderLive2D` 装一个异常钩子**，看它是否在中途抛错并跳过后续代码
   （用 `window.onerror` + 手动 replay）
④ 直接读 `<script>` 里那段源码，确认它在哪个函数体内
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
PREF = os.path.join(ROOT, '.diag', 'ultra')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_ultra'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10464', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10464/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=120, awaitp=False):
        mid[0] += 1
        p = {'expression': expr, 'returnByValue': True}
        if awaitp:
            p['awaitPromise'] = True
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate', 'params': p}))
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
    time.sleep(4.0)

    print('=' * 88)
    print('终极诊断：armIdleAutoTimer 的可见性')
    print('=' * 88)

    print('\n【① 页面实际加载的源码里有没有这段】')
    r = ev("""(async()=>{
      try{
        const res=await fetch('/gallery_v2/index.html?x='+Date.now());
        const txt=await res.text();
        const n1=(txt.match(/armIdleAutoTimer/g)||[]).length;
        const n2=(txt.match(/__l2ArmIdleAuto/g)||[]).length;
        const n3=(txt.match(/__l2IdleAutoState/g)||[]).length;
        const idx=txt.indexOf('window.__l2ArmIdleAuto');
        let ctx='';
        if(idx>0) ctx=txt.slice(Math.max(0,idx-600), idx+100).split('\\n').slice(-14).join('\\n');
        return JSON.stringify({n1:n1, n2:n2, n3:n3, ctx:ctx});
      }catch(e){ return 'ERR:'+e; }
    })()""", 60, awaitp=True)
    print(f'  {str(r)[:1200]}')

    print('\n【② 运行时全局】')
    r2 = ev("""(()=>{
      try{
        return JSON.stringify({
          hasArm: typeof window.__l2ArmIdleAuto,
          hasState: typeof window.__l2IdleAutoState,
          getTouchPart: typeof window.__l2GetTouchPart,
          errors: (window.__pageErrors||[]).slice(-5)
        });
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r2}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
