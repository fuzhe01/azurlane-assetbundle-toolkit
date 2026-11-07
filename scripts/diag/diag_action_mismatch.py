# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('diag_action_mismatch'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""B-ACTION-003 决定性实测：点 TouchIdle3 时，`name` 传进来的是什么？

## 判据（三个出口）
  ① `__L2_HITINFO()` —— 页面自己暴露的 hitarea 清单
  ② `__L2_HIT(x,y)` —— 给定坐标返回的命中区名
  ③ 直接调 `__l2ActionFor(name)` —— 查 ACTION_MAP 返回的 am

## 关键假设
若 `name` 传的是 `TouchIdle3` 而 `actionFor` 返 `touch_idle3`，那产品应该播对
⇒ 若播错，说明 `name` 不是 `TouchIdle3`（命中判定拿到的区名不同）
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10820

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', f'act_{int(time.time())}')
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
                    '--window-size=1300,900',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=adaerbote_3'
                    f'&ts={int(time.time()*1000)}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(120):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs
              if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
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


def ev(expr, t=30):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = (m.get('result') or {}).get('result', {})
            if (m.get('result') or {}).get('exceptionDetails'):
                det = (m['result']['exceptionDetails'] or {}).get('exception') or {}
                return {'__EXC': str(det.get('description') or '')[:170]}
            return r.get('value')
    return None


for _ in range(100):
    time.sleep(0.3)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()") is True:
        break
time.sleep(2.0)

print('=' * 88)
print('① ACTION_MAP 对 TouchIdle3 的返回')
print('=' * 88)
print(' ', ev("""(()=>{
  try{
    if(typeof window.__l2ActionFor!=='function') return 'NO_EXIT';
    const a=window.__l2ActionFor('TouchIdle3');
    return a? {action:a.action, type:a.type, num:a.num, draw:a.draw} : 'NULL';
  }catch(e){ return 'EXC:'+e; }
})()"""))
print('  TouchIdle4:', ev("""(()=>{
  try{ const a=window.__l2ActionFor('TouchIdle4');
    return a? {action:a.action} : 'NULL'; }catch(e){ return 'EXC'; }
})()"""))

print()
print('=' * 88)
print('② 页面暴露的 hitarea 清单（含 TouchIdle3？）')
print('=' * 88)
print('  __L2_HITINFO 存在:', ev("typeof window.__L2_HITINFO"))
r = ev("""(()=>{
  try{
    if(typeof window.__L2_HITINFO!=='function') return 'NO_EXIT';
    const a=window.__L2_HITINFO()||[];
    return {n:a.length, names:a.map(x=>typeof x==='string'?x:(x&&x.name)).slice(0,24)};
  }catch(e){ return 'EXC'; }
})()""")
print(' ', json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)

print()
print('=' * 88)
print('③ 直接调 fireTrigger 验产品路径')
print('=' * 88)
r2 = ev("""(()=>{
  try{
    const a=window.__l2ActionFor?window.__l2ActionFor('TouchIdle3'):null;
    if(!a) return 'no am';
    if(typeof window.__l2FireTest!=='function') return 'NO_FIRETEST_EXIT';
    const ok=window.__l2FireTest(a, 'TouchIdle3', false);
    const m=window.__l2ModelRef();
    const st=m.internalModel.motionManager.state;
    return {ok:ok, cur:st&&st.currentGroup};
  }catch(e){ return 'EXC:'+e; }
})()""")
print(' ', json.dumps(r2, ensure_ascii=False) if isinstance(r2, dict) else r2)

time.sleep(4.0)
print('  4s 后 cur:', ev("(()=>{try{const m=window.__l2ModelRef();"
                   "const s=m.internalModel.motionManager.state;"
                   "return s&&s.currentGroup;}catch(e){return 'EXC';}})()"))

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
