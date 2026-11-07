# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_talk_ready'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""定位 WF-16 第 6 步的真实失败点：为什么 `window.__l2LoadVoiceMap` 为 undefined。

判据（逐项排查）：
  ① `typeof window.__l2LoadVoiceMap` / `__l2LoadWords` 在真实页面里是什么
  ② 页面加载时有没有未捕获异常（用 CDP 收 console/exception）
  ③ 是否有更早的 SyntaxError / 顶层 throw 让整块 4 没执行完
  ④ READY 表达式第 3 行到底是哪一句
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10770

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'audit_talk')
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
                    '--window-size=1400,1000',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?_t={int(time.time()*1000)}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(90):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs
              if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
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
EVENTS = []


def cmd(method, params=None, t=60):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            return m
        if 'method' in m:
            EVENTS.append(m)
    return None


def ev(expr, t=60):
    r = cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                 'awaitPromise': True}, t)
    if not r:
        return None
    res = (r.get('result') or {}).get('result', {})
    if (r.get('result') or {}).get('exceptionDetails'):
        det = (r['result']['exceptionDetails'] or {}).get('exception') or {}
        return {'__EXC': str(det.get('description') or '')[:260]}
    return res.get('value')


# 开日志收集
cmd('Runtime.enable')
cmd('Log.enable')
time.sleep(3.0)
while True:
    ws.settimeout(0.05)
    try:
        m = json.loads(ws.recv())
        if 'method' in m:
            EVENTS.append(m)
    except Exception:
        break
ws.settimeout(240)

print('=' * 92)
print('① 出口是否真的存在')
print('=' * 92)
print('  typeof window.__l2LoadVoiceMap =', ev("typeof window.__l2LoadVoiceMap"))
print('  typeof window.__l2LoadWords    =', ev("typeof window.__l2LoadWords"))
print('  typeof window.__l2WordsOf      =', ev("typeof window.__l2WordsOf"))
print('  typeof loadVoiceMap (裸名)     =', ev("typeof loadVoiceMap"))
print('  window.__l2VoiceSnap 存在?     =', ev("typeof window.__l2VoiceSnap"))
print('  GALLERY.ships 条数             =',
      ev("(window.GALLERY&&window.GALLERY.ships)?window.GALLERY.ships.length:null"))

print()
print('=' * 92)
print('② 页面异常（Runtime.exceptionThrown / Log.entryAdded）')
print('=' * 92)
n = 0
for e in EVENTS:
    meth = e.get('method')
    if meth == 'Runtime.exceptionThrown':
        n += 1
        d = (e.get('params') or {}).get('exceptionDetails') or {}
        txt = (d.get('exception') or {}).get('description') or d.get('text') or ''
        print(f'  [EXC] L{d.get("lineNumber")}: {str(txt)[:200]}')
    elif meth == 'Log.entryAdded':
        en = (e.get('params') or {}).get('entry') or {}
        if en.get('level') in ('error', 'warning'):
            n += 1
            print(f'  [{en.get("level")}] {(en.get("text") or "")[:180]}')
print(f'  事件数: {n}')

print()
print('=' * 92)
print('③ 直接调出口（绕开裸名）')
print('=' * 92)
r = ev("""(async()=>{
  try{
    if(typeof window.__l2LoadVoiceMap!=='function') return {ok:false, why:'no export'};
    const [a,b]=await Promise.all([window.__l2LoadVoiceMap(), window.__l2LoadWords()]);
    return {ok:true, svKeys:Object.keys(a||{}).length, words:!!(b&&b.w),
            snap:(typeof window.__l2VoiceSnap==='function')?window.__l2VoiceSnap():null};
  }catch(e){ return {ok:false, err:String(e).slice(0,180)}; }
})()""", 60)
print(' ', json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
