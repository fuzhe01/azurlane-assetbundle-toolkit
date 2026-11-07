# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_moc3_lazy'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""第 3 问实测：`__MOC3_PARAMS` 首次读取是否返回 null，以及多久才可用。

## 代码分析（静态）
```
L1302-1306  getter:
    get(){
      if(!MOC3_PARAMS){ try{ loadMoc3Params(); }catch(e){} return null; }   ← 首次必返回 null
      return MOC3_PARAMS;
    }
L12242 预热: loadVoiceMap(); loadWords();     ← **没有 loadMoc3Params()**
⇒ 首次读 → 触发 fetch（异步）→ 当场返回 null
⇒ 第二次读（fetch 完成后）才拿到 Set
```
## 要实测的两件事
  ① 首次读是否 null
  ② 从首次读到可用，需要多久（决定「降级 vs 阻塞」的选择）
"""
import json, os, subprocess, sys, time, urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10780

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'audit_moc3')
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
                    '--disable-http-cache',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--window-size=1200,800',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=suweiaitongmeng_3'
                    f'&ts={int(time.time()*1000)}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(120):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs if 'gallery_v2' in x.get('url', '')]
        if tt:
            ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
            break
    except Exception:
        pass
    time.sleep(0.2)
if ws is None:
    print('✗ CDP 连不上')
    sys.exit(2)

mid = [0]


def ev(expr, t=25):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True,
                                   'awaitPromise': True}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = (m.get('result') or {}).get('result', {})
            if (m.get('result') or {}).get('exceptionDetails'):
                return 'EXC'
            return r.get('value')
    return None


print('=' * 88)
print('① 首次读取 __MOC3_PARAMS 是否 null')
print('=' * 88)
print('  首次:', ev("typeof window.__MOC3_PARAMS"))
print('  内容类型:', ev("(window.__MOC3_PARAMS===null)?'null':(typeof window.__MOC3_PARAMS)"))

print()
print('=' * 88)
print('② 等待并用状态判定（不主动触发，只看预热有没有覆盖）')
print('=' * 88)
t0 = time.time()
prev = None
for i in range(40):
    v = ev("(window.__MOC3_PARAMS===null||window.__MOC3_PARAMS===undefined)?'NOT_READY'"
           ":(Object.keys(window.__MOC3_PARAMS).length?('READY:'+Object.keys(window.__MOC3_PARAMS).length):'EMPTY')")
    if v != prev:
        print(f'  t={time.time()-t0:6.2f}s  {v}')
        prev = v
    if isinstance(v, str) and v.startswith('READY'):
        break
    time.sleep(0.25)

print()
print('=' * 88)
print('③ 现在验 §359 的 8 行是否能拿到表（suweiaitongmeng_3 有 2 行）')
print('=' * 88)
r = ev("""(()=>{
  const M=(window.__MOC3_PARAMS||{})['suweiaitongmeng_3'];
  if(!M) return {err:'no model entry'};
  return {n:M.size, has_touch_drag2:M.has('touch_drag2'), has_touch_drag1:M.has('touch_drag1'),
          has_fake:M.has('__nonexistent__')};
})()""", 25)
print(' ', json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)

print()
print('=' * 88)
print('④ 结论要点')
print('=' * 88)
print('  · 若 ① 是 null 且 ② 一直 NOT_READY ⇒ **页面从不预热 moc3 表**，')
print('    只有第一次有人读它时才触发 fetch ⇒ 那 8 行在第一帧必静默跳过')
print('  · 若 ② 很快 READY ⇒ 说明别处有预热（我没找到）')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
