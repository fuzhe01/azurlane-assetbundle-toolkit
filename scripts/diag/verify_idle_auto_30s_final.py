# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_idle_auto_30s_final'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""§328 之后：30s 自动播是否真的播了（一次真等 34 秒，读全诊断）。

判据：
  ① fired >= 1（定时器触发）
  ② err == null（无 ReferenceError）
  ③ why 以 'played:' 开头（成功路径）
  ④ __l2AutoPlayLog 至少 1 条，且动作名匹配 /^main_\\d+$/
  ⑤ 阴性：等待前 log 为 0
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'audit30s_c')
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10712
WAIT_S = 40

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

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
                    f'--remote-debugging-port={CDP}', '--remote-allow-origins=*',
                    f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--disable-background-timer-throttling',
                    '--disable-renderer-backgrounding',
                    '--disable-backgrounding-occluded-windows',
                    '--window-size=1400,1000',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=ougen_8'
                    f'&_t={int(time.time()*1000)}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(90):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs
              if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
        if tt:
            ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
            break
    except Exception:
        pass
    time.sleep(0.5)
if ws is None:
    print('✗ CDP 连不上')
    sys.exit(2)

mid = [0]


def ev(expr, t=90):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True,
                                   'awaitPromise': True}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = m.get('result', {})
            if r.get('exceptionDetails'):
                det = (r['exceptionDetails'] or {}).get('exception') or {}
                return {'__EXC': str(det.get('description') or '')[:250]}
            return r.get('result', {}).get('value')
    return None


for _ in range(90):
    time.sleep(0.8)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "const c=window.__l2CoreRef?window.__l2CoreRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel&&c);})()", 25) is True:
        break
time.sleep(3.5)

DIAG = r"""(()=>{
  try{
    const d=(window.__l2IdleAutoDiag?window.__l2IdleAutoDiag():null);
    return JSON.stringify({diag:d,
      log:(window.__l2AutoPlayLog||[]).slice(-6),
      st:(window.__l2IdleAutoState?window.__l2IdleAutoState():null)});
  }catch(e){ return 'ERR:'+e; }
})()"""

print('=' * 96)
print('§328 后：30s 自动播实效（真等 %d 秒，disable-throttling）' % WAIT_S)
print('=' * 96)

# ⓪ 出口自测
probe = ev("(()=>{return {hasDiag:(typeof window.__l2IdleAutoDiag==='function'),"
           "hasArm:(typeof window.__l2ArmIdleAuto==='function'),"
           "hasPlayExit:(typeof window.__l2play==='function')};})()", 25)
print('\n[\u24d0 \u51fa\u53e3\u81ea\u6d4b]', probe)
if not (isinstance(probe, dict) and probe.get('hasDiag') and probe.get('hasArm')):
    print('  ❌ 仪器不可用：缺 __l2IdleAutoDiag / __l2ArmIdleAuto ⇒ 结论作废')
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sys.exit(3)

before = ev(DIAG, 25)
print('\n【① 等待前（阴性：log 应为空）】')
print(' ', before)
b0 = {}
try:
    b0 = json.loads(before) if isinstance(before, str) else {}
except Exception:
    b0 = {}
print(f'  log 条数 = {len(b0.get("log") or [])}   diag={b0.get("diag")}')

# 主动武装（清干净起点）
ev("(()=>{try{window.__l2ArmIdleAuto();return 1;}catch(e){return 'ERR:'+e;}})()", 25)
print('\n【② 已主动武装】', ev(DIAG, 25))

print(f'\n【③ 真等 {WAIT_S} 秒】')
t0 = time.time()
ticks = []
while time.time() - t0 < WAIT_S:
    time.sleep(2.0)
    d = ev(DIAG, 25)
    ticks.append(d)
    try:
        j = json.loads(d) if isinstance(d, str) else {}
    except Exception:
        j = {}
    dg = j.get('diag') or {}
    print(f'  +{int(time.time()-t0):2}s  fired={dg.get("fired")} why={dg.get("why")} '
          f'err={dg.get("err")} log={len(j.get("log") or [])}')

final = ev(DIAG, 25)
print('\n【④ 最终】')
try:
    fj = json.loads(final)
except Exception:
    fj = {}
print(' ', json.dumps(fj, ensure_ascii=False, indent=1)[:1500])

print('\n【⑤ 判读】')
dg = fj.get('diag') or {}
log = fj.get('log') or []
ok_fired = (dg.get('fired') or 0) >= 1
ok_err = dg.get('err') is None
why = str(dg.get('why') or '')
ok_played = why.startswith('played:')
import re
ok_name = bool(log) and bool(re.match(r'^main_\d+$', str(log[-1][0])))
ok_neg = len(b0.get('log') or []) == 0
print(f'  ① fired>=1        : {ok_fired}  ({dg.get("fired")})')
print(f'  ② err==null       : {ok_err}  ({dg.get("err")})')
print(f'  ③ why=played:*    : {ok_played}  ({why})')
print(f'  ④ log 且 main_*   : {ok_name}  ({log[-1] if log else None})')
print(f'  ⑤ 阴性 log 起始为0 : {ok_neg}')
print()
if all([ok_fired, ok_err, ok_played, ok_name, ok_neg]):
    print('  ✅ **30s 自动播真的工作了**（5 条判据全过）')
elif ok_fired and ok_err and not ok_played:
    print(f'  ❌ 触发但没播：why={why} ⇒ 看 why 的取值定位（paused/action/emptypool/playfail/no-play-exit）')
else:
    print('  ❌ 未达判据，见上面明细')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
