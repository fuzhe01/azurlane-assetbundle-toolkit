# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_talk_timing'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""测 `window.__l2LoadVoiceMap` 在 navigate 之后**多久**才可用。

## 为什么这条决定第 6 步的修法
```
talk_verify.py L454-458:
    cmd('Page.navigate', url)
    time.sleep(3)                    ← 固定 3 秒
    ready = jev(READY)               ← READY 里**无条件**调 window.__l2LoadVoiceMap()

若 export 在 3 秒之后才定义 ⇒ TypeError
⇒ 修法必须是「轮询等它变成函数」，不是「把 3 秒改成 5 秒」（后者是堵，不是判据）
```
"""
import json, os, subprocess, sys, time, urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10771

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'audit_talk2')
os.makedirs(pref, exist_ok=True)
pe = pref.replace('\\', '\\\\')
kill = ("$ErrorActionPreference='SilentlyContinue';"
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                    f'--remote-debugging-port={CDP}', '--remote-allow-origins=*',
                    f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--window-size=1400,1000', 'about:blank'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(90):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs if x.get('webSocketDebuggerUrl')]
        if tt:
            ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
            break
    except Exception:
        pass
    time.sleep(0.5)
if ws is None:
    print('✗ CDP 连不上')
    sys.exit(2)

mid = [0]


def cmd(method, params=None, t=60):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            return m
    return None


def ev(expr, t=30):
    r = cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True}, t)
    if not r:
        return None
    res = (r.get('result') or {}).get('result', {})
    return res.get('value')


cmd('Page.enable')
t0 = time.time()
cmd('Page.navigate', {'url': f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ts={int(time.time()*1000)}'})

print('=' * 88)
print('navigate 后逐时刻采样（每 200ms）')
print('=' * 88)
print(f'{"t(s)":>6}  {"GALLERY":<10} {"export类型":<12} {"wordsOf":<10}')
samples = []
for i in range(40):
    time.sleep(0.2)
    t = round(time.time() - t0, 2)
    g = ev("(window.GALLERY&&window.GALLERY.ships)?window.GALLERY.ships.length:0")
    e = ev("typeof window.__l2LoadVoiceMap")
    w = ev("typeof window.__l2WordsOf")
    samples.append((t, g, e, w))
    print(f'{t:>6}  {str(g):<10} {str(e):<12} {str(w):<10}')
    if e == 'function' and g:
        break

print()
g_at = next((t for t, g, e, w in samples if g), None)
e_at = next((t for t, g, e, w in samples if e == 'function'), None)
print(f'  GALLERY 首次可用: {g_at}s')
print(f'  export 首次可用 : {e_at}s')
print(f'  ⇒ talk_verify 用固定 sleep(3)：{"够" if e_at and e_at <= 3 else "**不够 ⇒ TypeError**"}')
print()
print('=== 判据建议 ===')
print('  READY 里改成轮询：')
print('    for(let i=0;i<200;i++){ if(typeof window.__l2LoadVoiceMap===\'function\'')
print('                             && typeof window.__l2LoadWords===\'function\') break;')
print('                             await new Promise(r=>setTimeout(r,100)); }')
print('    if(typeof window.__l2LoadVoiceMap!==\'function\') return JSON.stringify({err:\'export 未就绪\'});')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
