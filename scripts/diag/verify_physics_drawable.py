# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_physics_drawable'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""④-4 最后一层：physics 效果必须从 **drawable 侧**观测（参数读回被 loadParameters 复原）。

## 为什么参数读回看不见 physics 写入（结构性原因，不是我测错）
vendor `update()` 顺序（已逐行核实）：
```
afterMotionUpdate → saveParameters() → ... → physics.evaluate()  ← 写 parameterValue 数组
→ beforeModelUpdate → model.update()   ← 用「含 physics 结果」的值算 drawable
→ loadParameters()                     ← **把所有参数值恢复成 saveParameters 的快照**
```
⇒ physics 的写入**只活到 model.update() 为止**，帧末被 loadParameters 抹掉
⇒ 任何 `getParameterValueById` 读回**必然看不到 physics 结果**
⇒ 判「physics 是否影响画面」只能看 drawable（opacity / 顶点中心），且要在 model.update 之后

## 判据
```
① 冻结 idle（避免曲线污染）
② pin Output 参数到 lo，等 1.5s，snapshot 全部 drawable
③ pin 到 hi，等 1.5s，snapshot
④ 若两档 drawable 有差异 ⇒ 该参数确实驱动画面（无论驱动源是我们还是 physics）
⑤ 关键补充：把 physics 的 Inputs **也**固定为两个不同档，重复 ②③
   · 若 Output 变化但画面不随 Output 变、而随 Input 变
     ⇒ **physics 在主导画面**（我们的 pin 被物理结果覆盖在渲染层）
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
CDP = 10741

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

MODEL = 'gaoxiong_7'
OUTP = 'Touch_drag21'
INS = ['Touch_drag31', 'Touch_drag32', 'Param205']

pref = os.path.join(ROOT, '.diag', 'phys5')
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
                    '--disable-background-timer-throttling',
                    '--window-size=1400,1000',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship={MODEL}'
                    f'&_t={int(time.time()*1000)}'],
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
                return {'__EXC': str(det.get('description') or '')[:200]}
            return r.get('result', {}).get('value')
    return None


for _ in range(90):
    time.sleep(0.8)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "const c=window.__l2CoreRef?window.__l2CoreRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel&&c);})()", 25) is True:
        break
time.sleep(3.5)

# ⓪ 仪器自测：physics 对象必须存在
print('【⓪ physics 对象自测】')
r = ev("""(()=>{
  const im=window.__l2ModelRef().internalModel;
  const ph=im.physics;
  const c=window.__l2CoreRef();
  const ix=c.getParameterIndex(%s);
  return {hasPhysics: !!ph,
    physicsKeys: ph? Object.keys(ph).slice(0,12):null,
    settings: ph && ph._physicsRig? (ph._physicsRig.settings||[]).length: null,
    outIdx: ix, outVal:+c.getParameterValueById(%s)};
})()""" % (json.dumps(OUTP), json.dumps(OUTP)), 30)
print(' ', r)
if not (isinstance(r, dict) and r.get('hasPhysics')):
    print('  ❌ **internalModel.physics 为 null ⇒ physics.evaluate 根本没被调用**')
    print('     （vendor: `(_c=this.physics)==null?void 0:_c.evaluate(model,dt)`）')
    print('     ⇒ ④-4「physics 覆盖玩家参数」在本模型上**完全不成立**（不只是一条静态路径）')

SNAP = r"""(()=>{
  const c=window.__l2CoreRef();
  const n=c.getDrawableCount();
  const out=[];
  for(let i=0;i<n;i++){
    let op=-1, cx=null, cy=null;
    try{ op=+c.getDrawableOpacity(i); }catch(e){}
    try{ const vp=c.getDrawableVertexPositions(i);
      if(vp&&vp.length>=2){ let sx=0,sy=0,k2=0;
        for(let k=0;k+1<vp.length;k+=2){ sx+=vp[k]; sy+=vp[k+1]; k2++; }
        cx=k2?sx/k2:null; cy=k2?sy/k2:null; } }catch(e){}
    out.push([i, +op.toFixed(4), cx===null?null:+cx.toFixed(3), cy===null?null:+cy.toFixed(3)]);
  }
  return out;
})()"""

PIN_OUT = r"""(()=>{
  const pm=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
  const k=%s; if(!pm[k]) pm[k]=Object.create(null);
  pm[k][%s]=%s; return 1;})()""" % (json.dumps(MODEL), json.dumps(OUTP), '%s')

PIN_IN = r"""(()=>{
  const pm=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
  const k=%s; if(!pm[k]) pm[k]=Object.create(null);
  const vals=%s;
  for(const n in vals) pm[k][n]=vals[n];
  return 1;})()""" % (json.dumps(MODEL), '%s')


def diff(a, b):
    ch = 0
    big = 0
    for x, y in zip(a, b):
        dop = abs((x[1] or 0) - (y[1] or 0))
        dcx = abs((x[2] or 0) - (y[2] or 0)) if (x[2] is not None and y[2] is not None) else 0
        dcy = abs((x[3] or 0) - (y[3] or 0)) if (x[3] is not None and y[3] is not None) else 0
        if dop > 0.02 or dcx > 0.05 or dcy > 0.05:
            ch += 1
        if dop > 0.2 or dcx > 0.5 or dcy > 0.5:
            big += 1
    return ch, big


print('\n【① 冻结 idle（关掉动作，避免曲线污染）】')
print(' ', ev("""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  if(im.motionManager){ im.motionManager.queueManager&&im.motionManager.queueManager.stopAllMotions();
    if(im.motionManager.groups){
      if(!im.motionManager.__bak) im.motionManager.__bak=im.motionManager.groups.idle;
      im.motionManager.groups.idle='__audit_frozen__';
    } }
  return 'frozen';
}catch(e){return 'ERR:'+e;}})()""", 30))
time.sleep(1.0)

print('\n【② Output pin 到 lo=0】')
ev(PIN_OUT % json.dumps(0), 25)
time.sleep(1.5)
s_lo = ev(SNAP, 40)
print('\n【③ Output pin 到 hi=6】')
ev(PIN_OUT % json.dumps(6), 25)
time.sleep(1.5)
s_hi = ev(SNAP, 40)

print('\n【④ diffs: Output 0 vs 6】')
if isinstance(s_lo, list) and isinstance(s_hi, list):
    ch, big = diff(s_lo, s_hi)
    print(f'  变化 drawable = {ch} / {len(s_lo)}  显著 = {big}')
else:
    ch = big = -1
    print('  ✗ 快照失败', s_lo, s_hi)

print('\n【⑤ 改测 Inputs（Output 保持 pin 在 0）】')
ev(PIN_IN % json.dumps({n: 0 for n in INS}), 25)
time.sleep(1.5)
s_in_lo = ev(SNAP, 40)
ev(PIN_IN % json.dumps({'Touch_drag31': 1, 'Touch_drag32': 3, 'Param205': 1}), 25)
time.sleep(1.5)
s_in_hi = ev(SNAP, 40)
if isinstance(s_in_lo, list) and isinstance(s_in_hi, list):
    chi, bigi = diff(s_in_lo, s_in_hi)
    print(f'  Inputs 0 vs 满 ⇒ drawable 变化 {chi} / {len(s_in_lo)}  显著 {bigi}')
    print(f'    ⇒ Inputs {"**能**驱动画面（说明 physics 在起作用）" if chi>0 else "不能驱动画面"}')
else:
    print('  ✗ 快照失败')

print('\n' + '=' * 88)
print('【结论】')
print('=' * 88)
if ch == 0:
    print(f'  · Output {OUTP} pin 0↔6：drawable 变化 **0** ⇒ 该参数在本模型上**不驱动任何图元**')
    print('    ⇒ 「physics 覆盖玩家参数」在这里**既无现象也无意义**（画面根本不看它）')
elif ch > 0:
    print(f'  · Output pin 0↔6：drawable 变化 {ch} ⇒ 该参数确实驱动画面')
    print('    ⇒ 需再判「驱动源是我们的 pin 还是 physics」——看 ⑤ 的 Inputs 实验')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
