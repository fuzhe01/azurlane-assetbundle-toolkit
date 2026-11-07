# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('diag_clip_finished'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""决定性回答：哪个出口才是「clip 真的播完」的权威判据。

## 我从 vendor 源码读到的机制（逐字）
```
CubismMotionManager.updateMotion(model, dt):
    this._userTimeSeconds += dt
    const updated = super.doUpdateMotion(model, this._userTimeSeconds)
    if (this.isFinished()) { this._currentPriority = 0 }      ← ★
    return updated

CubismMotionQueueManager.isFinished():
    let i=0
    while(i<this._motions.length){
        const e=this._motions[i]
        if(e==null){ this._motions.splice(i,1); continue }
        if(!e.isFinished()) return false
        i++
    }
    return true

MotionManager.update(model, now):
    if(this.isFinished()){
        if(this.playing){ this.playing=false; this.emit("motionFinish") }
        ...
        this.state.complete()                                    ← currentGroup = undefined
        if(this.state.shouldRequestIdleMotion()) startRandomMotion(idle)
    }
    return this.updateParameters(model, now)
```

## ⇒ 三个出口的语义（关键差异）
```
`state.currentGroup`  = **最后请求的组**，在 `state.complete()` 时才被清（= isFinished 之后）
                        ⇒ 但 complete 与 startRandomMotion(idle) **在同一帧**
                        ⇒ 外部永远看不到 undefined ⇒ 看到的是 idle
                        ⇒ **它不表示"该 clip 已播完"** ← 父代理的怀疑正确

`currentPriority`     = 动作优先级，**isFinished 时被清零**
                        ⇒ 0 就代表"没有动作在播"
                        ⇒ **这是最直接的"播完"判据**

`isFinished()`        = 队列里所有 motionQueueEntry 都 isFinished
                        ⇒ **最权威**（它就是 complete/priority 清零的上游判据）
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10920

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', f'fin_{int(time.time())}')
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
for _ in range(150):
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


for _ in range(120):
    time.sleep(0.3)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()") is True:
        break
time.sleep(2.5)

# 三个出口一起读
PROBE = r"""(()=>{
  try{
    const m=window.__l2ModelRef(); const im=m.internalModel;
    const mm=im.motionManager; const st=mm.state;
    const c=im.coreModel;
    const ix=c.getParameterIndex('ButtHeart1');
    const raw=(c._model&&c._model.parameters&&c._model.parameters.values)||null;
    const sp=(c._savedParameters)||null;
    let qlen=null, qfin=[];
    try{ const q=mm._motions||[]; qlen=q.length;
      for(let i=0;i<q.length;i++) qfin.push(!!(q[i]&&q[i].isFinished&&q[i].isFinished())); }catch(e){}
    return {
      v: raw? +raw[ix] : null,
      saved: sp? (+sp[ix]).toFixed(3) : null,
      cur: String((st&&st.currentGroup)||''),
      prio: st&&st.currentPriority,
      isFin: (typeof mm.isFinished==='function')? mm.isFinished() : null,
      qlen: qlen, qfin: qfin,
    };
  }catch(e){ return {exc:String(e).slice(0,150)}; }
})()
"""

print('=' * 92)
print('① 播 touch_idle11（12.5 秒），逐秒对比三个出口')
print('=' * 92)
print(f'{"t":>4}  {"v":>10}  {"saved":>10}  {"cur":<12} {"prio":>5}  {"isFin":>6}  {"qlen":>5}  qfin')
ev("(()=>{try{window.__l2play('touch_idle11');return 1;}catch(e){return 0;}})()", 25)
for i in range(18):
    time.sleep(1.0)
    r = ev(PROBE)
    if isinstance(r, dict):
        print(f"{i+1:>4}  {str(r.get('v')):>10}  {str(r.get('saved')):>10}  "
              f"{str(r.get('cur'))[:12]:<12} {str(r.get('prio')):>5}  "
              f"{str(r.get('isFin')):>6}  {str(r.get('qlen')):>5}  {r.get('qfin')}")

print()
print('=' * 92)
print('② 紧接着播 touch_idle24（4 秒）')
print('=' * 92)
ev("(()=>{try{window.__l2play('touch_idle24');return 1;}catch(e){return 0;}})()", 25)
for i in range(12):
    time.sleep(1.0)
    r = ev(PROBE)
    if isinstance(r, dict):
        print(f"{i+1:>4}  {str(r.get('v')):>10}  {str(r.get('saved')):>10}  "
              f"{str(r.get('cur'))[:12]:<12} {str(r.get('prio')):>5}  "
              f"{str(r.get('isFin')):>6}  {str(r.get('qlen')):>5}  {r.get('qfin')}")

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
