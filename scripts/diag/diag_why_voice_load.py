#!/usr/bin/env python3
"""§381 抓语音表的**真实调用栈**：纯首页为什么加载 11.2MB。

## 已知
```
纯首页（无 ?ship=）：skin_words 5994KB + skin_voice 5596KB = **11756KB**
而 L12495 `if(!s) return;` 说明 `openShip` 不会被调用
⇒ 语音表是从**别的路径**加载的
```

## 做法（决定性：拦 fetch 打栈）
```
在页面加载前注入 hook：包一层 window.fetch，
当 URL 命中 skin_words/skin_voice 时，捕获 new Error().stack 的前 6 行
⇒ 就能看到是哪个函数发起的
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

HOOK = r"""
window.__WHY = [];
(function(){
  const orig = window.fetch;
  window.fetch = function(input, init){
    try{
      const u = (typeof input === 'string') ? input : (input && input.url) || '';
      if(/skin_words|skin_voice/.test(u)){
        const st = (new Error()).stack || '';
        window.__WHY.push({url: u.split('/').pop().split('?')[0],
                           stack: st.split('\n').slice(1, 7).join(' | ')});
      }
    }catch(e){}
    return orig.apply(this, arguments);
  };
})();
"""


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_why_voice_load'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    base = 'http://127.0.0.1:8778/gallery_v2/index.html'
    try:
        urllib.request.urlopen(base, timeout=6)
    except Exception as e:
        print(f'✗ 服务器不可用（{e}）')
        return 3

    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'why_{int(time.time())}')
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
                        '--remote-debugging-port=10850', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        'about:blank'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10850/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if x.get('type') == 'page' and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ CDP 连不上')
        return 3
    mid = 0

    def cmd(m, p=None, t=180):
        nonlocal mid
        mid += 1
        ws.send(json.dumps({'id': mid, 'method': m, 'params': p or {}}))
        end = time.time() + t
        while time.time() < end:
            r = json.loads(ws.recv())
            if r.get('id') == mid:
                return r.get('result', {})
        return {}

    def ev(expr, t=120):
        r = cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}, t)
        d = r.get('exceptionDetails')
        if d:
            return 'EVALERR ' + str((d.get('exception') or {}).get('description') or '')[:160]
        return r.get('result', {}).get('value')

    cmd('Page.enable')
    cmd('Page.addScriptToEvaluateOnNewDocument', {'source': HOOK})
    cmd('Page.navigate', {'url': base})

    # 等就绪
    for _ in range(120):
        time.sleep(0.25)
        v = ev("(()=>typeof window.GALLERY!=='undefined'&&!!window.GALLERY.ships)()", 20)
        if v is True:
            break
    time.sleep(5.0)   # 等所有 fetch 发完

    print('=' * 76)
    print('§381 纯首页语音表加载的**真实调用栈**')
    print('=' * 76)
    r = ev("(()=>{try{return JSON.stringify(window.__WHY||[])}catch(e){return 'ERR'}})()", 30)
    print(f'\n抓到 {len(json.loads(r)) if isinstance(r, str) and r.startswith("[") else "?"} 次 fetch：\n')
    try:
        items = json.loads(r) if isinstance(r, str) and r.startswith('[') else []
    except Exception:
        items = []
    for i, it in enumerate(items, 1):
        print(f'  [{i}] {it.get("url")}')
        print(f'      stack: {it.get("stack")[:220]}')
        print()

    if not items:
        print('  ⚠️ 没抓到 ⇒ hook 未生效或表不是 fetch 加载的（可能是 <script> / XHR）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())