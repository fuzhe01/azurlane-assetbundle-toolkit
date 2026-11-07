# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('diag_page_state'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""诊断：为什么 kubo_2 页面里 __l2ModelRef / __l2Ticker 不存在？

## 关键线索
```
帧率正常 59.9 fps ⇒ 页面活着
但 __l2ModelRef / __l2Ticker / __MOTION_CURVES 全部不可用
⇒ 说明 **renderLive2D 从未执行**（那些出口都在 renderLive2D 内注册）
⇒ 而模型就绪耗时 24.1s 是我循环等的超时，不是"就绪"
```
## 判据
  ① 页面当前 URL / ship 参数是否生效
  ② 卡片列表里 kubo_2 是否存在
  ③ 有没有点击/自动进入模型
  ④ 页面异常
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10792

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'audit_perf3')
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
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=kubo_2'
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


def ev(expr, t=40):
    r = cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True}, t)
    if not r:
        return None
    res = (r.get('result') or {}).get('result', {})
    if (r.get('result') or {}).get('exceptionDetails'):
        det = (r['result']['exceptionDetails'] or {}).get('exception') or {}
        return {'__EXC': str(det.get('description') or '')[:200]}
    return res.get('value')


cmd('Runtime.enable')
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

print('=' * 88)
print('① 页面状态')
print('=' * 88)
print('  location:', ev("location.href"))
print('  GALLERY ships:', ev("(window.GALLERY&&window.GALLERY.ships)?window.GALLERY.ships.length:0"))
print('  卡片数:', ev("document.querySelectorAll('.card').length"))
print('  __l2ModelRef:', ev("typeof window.__l2ModelRef"))
print('  __l2CoreRef:', ev("typeof window.__l2CoreRef"))
print('  __l2Ticker:', ev("typeof window.__l2Ticker"))
print('  __l2ArmIdleAuto:', ev("typeof window.__l2ArmIdleAuto"))

print()
print('=' * 88)
print('② kubo_2 卡片是否存在 + 是否已点开')
print('=' * 88)
r = ev("""(()=>{
  const cards=[...document.querySelectorAll('.card')];
  const hits=cards.filter(c=>{
    const py=(c.querySelector('.py')||{}).textContent||'';
    return String(py).indexOf('kubo_2')>=0;
  });
  return {total:cards.length, kuboHits:hits.length,
    firstKeys: hits.slice(0,3).map(c=>((c.querySelector('.py')||{}).textContent||'').slice(0,40))};
})()""")
print(' ', json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)

print()
print('=' * 88)
print('③ 页面异常（前 10 条）')
print('=' * 88)
n = 0
for e in EVENTS:
    if e.get('method') == 'Runtime.exceptionThrown':
        d = (e.get('params') or {}).get('exceptionDetails') or {}
        txt = (d.get('exception') or {}).get('description') or d.get('text') or ''
        print(f'  [EXC] L{d.get("lineNumber")}: {str(txt)[:170]}')
        n += 1
        if n >= 10:
            break
if n == 0:
    print('  （无异常）')

print()
print('=' * 88)
print('④ 显现层：全屏层 / canvas')
print('=' * 88)
print(' ', ev("""(()=>{
  const o={};
  o.canvas=document.querySelectorAll('canvas').length;
  o.wrap=!!document.getElementById('l2Wrap')||!!document.querySelector('.l2stage');
  o.overlayOpen=!!document.querySelector('.overlay.open, .modal.open, #viewer.open');
  return o;
})()"""))

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
