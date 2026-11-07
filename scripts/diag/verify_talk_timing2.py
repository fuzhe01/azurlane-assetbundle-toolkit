# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_talk_timing2'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""重测：直接以目标 URL 启动（不走 Page.navigate），逐时刻采 export/GALLERY 可用性。

上一次用 about:blank + navigate，采样窗口里 GALLERY 恒 0 ⇒ 可能是我 navigate 打断加载
⇒ 这次改成和 talk_verify 相同的方式：启动即目标 URL，然后从 t≈0 开始采样。
"""
import json, os, subprocess, sys, time, urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10772

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'audit_talk3')
os.makedirs(pref, exist_ok=True)
pe = pref.replace('\\', '\\\\')
kill = ("$ErrorActionPreference='SilentlyContinue';"
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

t_start = time.time()
chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                    f'--remote-debugging-port={CDP}', '--remote-allow-origins=*',
                    f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--window-size=1400,1000',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ts={int(time.time()*1000)}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(120):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs
              if 'gallery_v2' in x.get('url', '')]
        if tt:
            ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
            break
    except Exception:
        pass
    time.sleep(0.1)
if ws is None:
    print('✗ CDP 连不上')
    sys.exit(2)

mid = [0]


def ev(expr, t=20):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = (m.get('result') or {}).get('result', {})
            if (m.get('result') or {}).get('exceptionDetails'):
                return 'EXC'
            return r.get('value')
    return None


t_conn = time.time()
print('=' * 88)
print(f'CDP 连接建立于启动后 {t_conn - t_start:.2f}s；从此刻起采样')
print('=' * 88)
print(f'{"t(s)":>6}  {"GALLERY":<9} {"__l2LoadVoiceMap":<18} {"__l2WordsOf":<12}')

rows = []
for i in range(60):
    t = round(time.time() - t_conn, 2)
    g = ev("(window.GALLERY&&window.GALLERY.ships)?window.GALLERY.ships.length:0")
    e = ev("typeof window.__l2LoadVoiceMap")
    w = ev("typeof window.__l2WordsOf")
    rows.append((t, g, e, w))
    if i % 2 == 0 or e == 'function':
        print(f'{t:>6}  {str(g):<9} {str(e):<18} {str(w):<12}')
    if e == 'function' and g:
        break
    time.sleep(0.25)

print()
g_ok = next((t for t, g, e, w in rows if g), None)
e_ok = next((t for t, g, e, w in rows if e == 'function'), None)
print(f'  GALLERY 首次可用 : {g_ok}s（相对 CDP 连上）')
print(f'  export 首次可用  : {e_ok}s')
print()
if e_ok is not None:
    print(f'  ⇒ export 在 {e_ok}s 就可用')
    print(f'  ⇒ talk_verify 的 sleep(3) {"够用" if e_ok <= 3 else "**不够**"}'
          f'（但注意这个 3 秒是 navigate 之后，不是 CDP 连上之后）')
else:
    print('  ⇒ 采样窗口内 export 一直不可用 ⇒ 需要更长窗口')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
