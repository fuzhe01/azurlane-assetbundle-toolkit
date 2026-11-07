# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('diag_107499'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""决定性取证：10.7499 从哪来？

## 已知
```
touch_idle11 曲线: 0→4@1→8@4→12@8→12@12.5
  反解 v=10.7499 ⇒ 落在段C（v 8→12, t 4→8），t≈6.750s
⇒ 10.7499 = touch_idle11 播放到 **6.750 秒** 时的曲线值
⇒ 若该值被"钉住"（存入 _savedParameters 或 pins）⇒ 之后一直被 loadParameters 复原
```
## 判据（三处同时读）
  ① core 当前值
  ② `_savedParameters[ix]`（存档值 —— loadParameters 每帧从这里复原）
  ③ pins 里有没有该参数（paramExec.getLast / __costumePinsByModel / actionStatePins）
  ④ 若 ② == 10.7499 ⇒ **存档被污染** ⇒ 这才是根因（不是 pin）
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10910

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', f'd107499_{int(time.time())}')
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
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=ougen_8'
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
time.sleep(2.5)

PROBE = r"""(()=>{
  try{
    const m=window.__l2ModelRef(); const im=m.internalModel;
    const c=im.coreModel;
    const ix=c.getParameterIndex('ButtHeart1');
    const raw=(c._model&&c._model.parameters&&c._model.parameters.values)||null;
    const sp=(c._savedParameters)||null;
    const st=im.motionManager.state;
    const pe=(window.__l2ParamExecRef?window.__l2ParamExecRef():null);
    const last=(pe&&pe.getLast)?pe.getLast():null;
    const as=(window.__actionStatePinsByModel||{})['ougen_8']||{};
    const cp=(window.__costumePinsByModel||{})['ougen_8']||{};
    return {
      v: raw? +raw[ix] : null,
      saved: sp? +sp[ix] : null,                     /* ★ 关键 */
      savedIsNaN: sp? isNaN(sp[ix]) : null,
      cur: st&&st.currentGroup, prio: st&&st.currentPriority,
      inLast: !!(last && last['ButtHeart1']),
      lastVal: (last && last['ButtHeart1'])? last['ButtHeart1'] : null,
      inAS: 'ButtHeart1' in as, asVal: as['ButtHeart1'],
      inCostume: 'ButtHeart1' in cp, cpVal: cp['ButtHeart1'],
      skipIdx: (window.__l2WdvSkipIdx? Array.from(window.__l2WdvSkipIdx()) : null),
    };
  }catch(e){ return {exc:String(e).slice(0,150)}; }
})()
"""

print('=' * 88)
print('① 基线（刚进页面）')
print('=' * 88)
print(' ', json.dumps(ev(PROBE), ensure_ascii=False))

print()
print('=' * 88)
print('② 播 touch_idle11，逐秒观察 v 与 saved 的关系')
print('=' * 88)
ev("(()=>{try{window.__l2play('touch_idle11');return 1;}catch(e){return 0;}})()", 25)
for i in range(16):
    time.sleep(1.0)
    r = ev(PROBE)
    if isinstance(r, dict):
        print(f"  t=+{i+1:2}s v={r.get('v')}  saved={r.get('saved')}  cur={r.get('cur')}  "
              f"inLast={r.get('inLast')} as={r.get('inAS')} costume={r.get('inCostume')}")

print()
print('=' * 88)
print('③ 播 touch_idle24（复位），观察是否归 0 以及 saved 是否被污染')
print('=' * 88)
ev("(()=>{try{window.__l2play('touch_idle24');return 1;}catch(e){return 0;}})()", 25)
for i in range(14):
    time.sleep(1.0)
    r = ev(PROBE)
    if isinstance(r, dict):
        print(f"  t=+{i+1:2}s v={r.get('v')}  saved={r.get('saved')}  cur={r.get('cur')}  "
              f"skipIdx={r.get('skipIdx')}")

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
