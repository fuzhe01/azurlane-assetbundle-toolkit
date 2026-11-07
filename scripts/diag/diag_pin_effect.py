# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('diag_pin_effect'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""实测关键矛盾：constWins=0 但 nature=const ⇒ state pins 段到底执行了没？

## 判据（五个出口，缺一不可）
  ① `__actionStatePinsByModel['ougen_8']` 里有无 ButtHeart1 —— 决定 for 循环进不进
  ② `_curveSetOf('idle')` 运行时是否为空 —— 决定走 if 还是 else
  ③ `_curveNatureOf('idle','ButtHeart1','ougen_8')` 运行时返回值
  ④ `__l2PinsConstWins` / `__l2PinsSkipByCurve` / `__l2CurveNatureMissing` 三计数
  ⑤ `paramExec.getLast()['ButtHeart1']` —— pin 裁决结果（这是"pin 是否赢"的直接证据）
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10810

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', f'pinprobe_{int(time.time())}')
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
                return {'__EXC': str(det.get('description') or '')[:160]}
            return r.get('value')
    return None


for _ in range(90):
    time.sleep(0.3)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()") is True:
        break
time.sleep(2.0)

print('=' * 88)
print('⓪ 基线（刚进页面，未播动作）')
print('=' * 88)
print('  ① actionStatePins:', ev("""(()=>{
  const A=(window.__actionStatePinsByModel||{})['ougen_8'];
  if(!A) return 'NO_AS';
  return {keys:Object.keys(A), n:Object.keys(A).length,
          ButtHeart1:A['ButtHeart1']};
})()"""))
print('  ② curveSetOf(idle):', ev("""(()=>{
  if(typeof window.__l2CurveSetOf!=='function') return 'NO_EXIT';
  const s=window.__l2CurveSetOf('idle');
  if(!s) return 'NULL';
  return {size: typeof s.size==='number'?s.size:'?',
          hasButtHeart1: s.has? s.has('ButtHeart1'): '?',
          hasShoseOff: s.has? s.has('ShoseOff'): '?'};
})()"""))
print('  ③ natureOf:', ev("""(()=>{
  if(typeof window.__l2CurveNatureOf!=='function') return 'NO_EXIT';
  return {idleButt:window.__l2CurveNatureOf('idle','ButtHeart1','ougen_8'),
          idleShose:window.__l2CurveNatureOf('idle','ShoseOff','ougen_8')};
})()"""))
print('  ④ 三计数:', ev("({constWins:window.__l2PinsConstWins||0,"
                    "skipByCurve:window.__l2PinsSkipByCurve||0,"
                    "natureMissing:window.__l2CurveNatureMissing||0})"))
print('  ⑤ paramExec.last:', ev("""(()=>{
  const pe=window.__l2ParamExecRef?window.__l2ParamExecRef():null;
  if(!pe||!pe.getLast) return 'NO_PE';
  const L=pe.getLast()||{};
  return {hasButt:!!L['ButtHeart1'], butt:L['ButtHeart1'],
          hasShose:!!L['ShoseOff'], shose:L['ShoseOff'], nKeys:Object.keys(L).length};
})()"""))

print()
print('=' * 88)
print('① 播 touch_idle11（写入 pins）')
print('=' * 88)
SW = """(()=>{
  const cards=[...document.querySelectorAll('.card')];
  for(const c of cards){
    const py=(c.querySelector('.py')||{}).textContent||'';
    if(String(py).indexOf('ougen_8')>=0){ c.click(); return 'clicked'; }
  }
  return 'NO_CARD';
})()"""
print('  点击卡片:', ev(SW, 30))
time.sleep(6.0)

print('  动作组:', ev("(()=>{try{const m=window.__l2ModelRef();"
                 "const s=m&&m.internalModel&&m.internalModel.motionManager&&m.internalModel.motionManager.state;"
                 "return {cur:s&&s.currentGroup, prio:s&&s.currentPriority};}catch(e){return 'EXC';}})()"))
print('  as 现状:', ev("""(()=>{
  const A=(window.__actionStatePinsByModel||{})['ougen_8']||{};
  return {n:Object.keys(A).length, keys:Object.keys(A).slice(0,8), ButtHeart1:A['ButtHeart1']};
})()"""))

print()
print('=' * 88)
print('② 手动播 touch_idle11 并观察 pins 变化')
print('=' * 88)
PLAY = """(()=>{
  try{
    const m=window.__l2ModelRef(); const im=m.internalModel;
    const truth=(typeof window.__l2TruthFor==='function')?window.__l2TruthFor('touch_idle11'):null;
    const A=(window.__actionStatePinsByModel||{});
    if(!A['ougen_8']) A['ougen_8']={};
    if(truth) for(const k in truth){ A['ougen_8'][k]=truth[k]; }
    const before={constWins:window.__l2PinsConstWins||0, skip:window.__l2PinsSkipByCurve||0};
    im.motionManager.startMotion('touch_idle11', 0, 3);
    return {truth:truth, asAfter:Object.keys(A['ougen_8']), before:before};
  }catch(e){ return {err:String(e)}; }
})()"""
print(' ', json.dumps(ev(PLAY, 30), ensure_ascii=False))

for i in range(8):
    time.sleep(1.0)
    r = ev("""(()=>{
      const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
      const st=m.internalModel.motionManager.state;
      const A=(window.__actionStatePinsByModel||{})['ougen_8']||{};
      return {t:'+'+%d,
        cur:st&&st.currentGroup, prio:st&&st.currentPriority,
        v:+c.getParameterValueById('ButtHeart1'),
        pin:A['ButtHeart1'],
        constWins:window.__l2PinsConstWins||0,
        skip:window.__l2PinsSkipByCurve||0,
        nature:(typeof window.__l2CurveNatureOf==='function')?
               window.__l2CurveNatureOf(st&&st.currentGroup,'ButtHeart1','ougen_8'):'NO_EXIT'};
    })()""" % i)
    if isinstance(r, dict):
        print(f"  t=+{i}s cur={r.get('cur')} prio={r.get('prio')} v={r.get('v')} "
              f"pin={r.get('pin')} constWins={r.get('constWins')} skip={r.get('skip')} "
              f"nature={r.get('nature')}")
    else:
        print(f'  t=+{i}s 读数失败: {r}')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
