# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_physics_at_update'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""④-4 终极判据：在 `core.update()` 入口读参数 —— 这是「渲染实际使用的值」。

## 为什么这是唯一正确的观测点
vendor 帧序（已逐行核实）：
```
afterMotionUpdate      ← 我们在这写（§311 落点）
saveParameters()       ← 快照
expression/eyeBlink/focus/natural
physics.evaluate()     ← 可能覆盖 parameterValue 数组
pose
beforeModelUpdate
model.update()         ← ★ **这里读到的参数值 = 画面上真正用的值**
loadParameters()       ← 抹回快照 ⇒ 之后的任何读回都看不到 physics
```
⇒ 包 `CubismModel.update`，在**进入时**（即 loadParameters 之前）读参数，
   得到的就是「渲染真正用的值」。

## 判据（三组对照）
```
A 组：pin Output 参数 = 6（我们写 6），physics Inputs 全 0
      · 若 core.update 入口读到 6  ⇒ 我们的值赢了
      · 若读到别的值              ⇒ physics 覆盖了
B 组：pin Output 参数 = 0，physics Inputs 拉满
      · 若读到非 0               ⇒ physics 在写它
      · 若读到 0                 ⇒ physics 不写它
C 组（阴性对照，证明仪器有区分力）：pin 一个**非** physics Output 的参数 = 一个值，
      该值必须出现在 core.update 入口读数里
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
CDP = 10742

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

MODEL = 'gaoxiong_7'
OUTP = 'Touch_drag21'
CTRL = 'Touch_drag19'
INS = ['Touch_drag31', 'Touch_drag32', 'Param205']

pref = os.path.join(ROOT, '.diag', 'phys6')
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

# Ⓜ 包 core.update：进入时记录 3 个参数的值
INST = r"""(()=>{
  try{
    if(window.__AUDIT_U) return {already:true};
    const c=window.__l2CoreRef();
    const W=window.__AUDIT_U={frames:0, samples:[], pid:%s, ctrl:%s, ins:%s};
    const orig=c.update.bind(c);
    c.update=function(){
      try{
        W.frames++;
        if(W.samples.length<2000){
          const r={f:W.frames,
            out:+c.getParameterValueById(W.pid),
            ctrl:+c.getParameterValueById(W.ctrl),
            ins:{}};
          for(const n of W.ins){ try{ r.ins[n]=+c.getParameterValueById(n); }catch(e){ r.ins[n]=null; } }
          W.samples.push(r);
        }
      }catch(e){}
      return orig();
    };
    return {ok:true};
  }catch(e){ return {err:String(e)}; }
})()""" % (json.dumps(OUTP), json.dumps(CTRL), json.dumps(INS))

print('=' * 96)
print('④-4 终极判据：core.update 入口读参数（渲染真正用的值）')
print('=' * 96)
print('\n【Ⓜ 埋点】', ev(INST, 30))

PIN = r"""(()=>{
  const pm=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
  const k=%s; if(!pm[k]) pm[k]=Object.create(null);
  const vals=%s;
  for(const n in vals) pm[k][n]=vals[n];
  return 1;})()""" % (json.dumps(MODEL), '%s')

CLEAR = r"""(()=>{
  const pm=(window.__costumePinsByModel||{})[%s]||{};
  for(const n in pm) delete pm[n];
  return 1;})()""" % json.dumps(MODEL)


def mark(label):
    return ev("(()=>{const W=window.__AUDIT_U; W.mark=(W.mark||0)+1;"
              "W.marks=W.marks||{}; W.marks[%s]=W.frames; return W.frames;})()"
              % json.dumps(label), 25)


def collect(label, n=60):
    """取该标记之后的 n 帧样本并统计"""
    r = ev("""(()=>{
      const W=window.__AUDIT_U;
      const from=(W.marks||{})[%s]||0;
      const sub=W.samples.filter(s=>s.f>=from).slice(0,%d);
      if(!sub.length) return {n:0};
      const outs=sub.map(s=>s.out);
      const ctrls=sub.map(s=>s.ctrl);
      const stat=(a)=>({min:Math.min.apply(null,a),max:Math.max.apply(null,a),
                        first:a[0], last:a[a.length-1]});
      const insStat={};
      for(const k in sub[0].ins){
        const a=sub.map(s=>s.ins[k]).filter(x=>x!==null);
        if(a.length) insStat[k]=stat(a);
      }
      return {n:sub.length, out:stat(outs), ctrl:stat(ctrls), ins:insStat};
    })()""" % (json.dumps(label), n), 30)
    return r


# 先冻结动作
print('\n【① 冻结】', ev("""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  im.motionManager.queueManager&&im.motionManager.queueManager.stopAllMotions();
  if(im.motionManager.groups){
    if(!im.motionManager.__bak) im.motionManager.__bak=im.motionManager.groups.idle;
    im.motionManager.groups.idle='__audit_frozen__';
  }
  return 'frozen';}catch(e){return 'ERR:'+e;}})()""", 30))
time.sleep(1.0)

print('\n【A 组：pin Output=6，Inputs=0】')
ev(CLEAR, 25)
ev(PIN % json.dumps({OUTP: 6, CTRL: 0, **{n: 0 for n in INS}}), 25)
mark('A')
time.sleep(2.0)
a = collect('A')
print(f'  core.update 入口读数（{a.get("n")} 帧）:')
print(f'    {OUTP:16} = {a.get("out")}')
print(f'    {CTRL:16} = {a.get("ctrl")}   ← 阴性对照（非 physics Output，应为 0）')
print(f'    inputs = {a.get("ins")}')

print('\n【B 组：pin Output=0，Inputs 拉满】')
mark('B')
ev(PIN % json.dumps({OUTP: 0, **{'Touch_drag31': 1, 'Touch_drag32': 3, 'Param205': 1}}), 25)
time.sleep(2.0)
b = collect('B')
print(f'  core.update 入口读数（{b.get("n")} 帧）:')
print(f'    {OUTP:16} = {b.get("out")}   ← 若 ≠0 说明 physics 在写它')
print(f'    {CTRL:16} = {b.get("ctrl")}')
print(f'    inputs = {b.get("ins")}')

print('\n【C 组：阴性对照 —— pin 非 physics 参数 CTRL=1，必须出现在读数里】')
mark('C')
ev(PIN % json.dumps({CTRL: 1, **{n: 0 for n in INS}}), 25)
time.sleep(2.0)
c = collect('C')
print(f'  core.update 入口读数（{c.get("n")} 帧）:')
print(f'    {CTRL:16} = {c.get("ctrl")}   ← 必须 ≈1')
print(f'    {OUTP:16} = {c.get("out")}')

print('\n' + '=' * 96)
print('【判读】')
print('=' * 96)


def rng(d):
    if not isinstance(d, dict) or 'min' not in d:
        return None
    return (d['min'], d['max'], d['last'])


A_out = rng((a or {}).get('out'))
B_out = rng((b or {}).get('out'))
C_ctrl = rng((c or {}).get('ctrl'))
A_ctrl = rng((a or {}).get('ctrl'))

print(f'  A: {OUTP}={A_out}   (我们 pin 了 6)')
print(f'  B: {OUTP}={B_out}   (我们 pin 了 0，Inputs 拉满)')
print(f'  A: {CTRL}={A_ctrl}   (pin 了 0)')
print(f'  C: {CTRL}={C_ctrl}   (pin 了 1 ⇒ 仪器有区分力 = {C_ctrl and abs(C_ctrl[2]-1)<0.05})')
print()

ok_instr = C_ctrl is not None and abs(C_ctrl[2] - 1) < 0.06
if not ok_instr:
    print('  ⚠️ 阴性对照失败（CTRL pin=1 没出现在 core.update 读数里）⇒ 仪器无效，结论作废')
else:
    print('  ✅ 阴性对照通过：仪器能读到我们 pin 的值')
    if A_out and abs(A_out[2] - 6) < 0.06:
        print(f'  A 组：渲染用值 = 6（=我们的 pin）⇒ **我们的写入赢了 Output**')
    else:
        print(f'  A 组：渲染用值 = {A_out} ≠ 6 ⇒ 有别的写者覆盖（可能是 physics）')
    if B_out:
        if abs(B_out[2]) > 0.06:
            print(f'  B 组：Inputs 拉满 + pin Output=0 ⇒ 渲染用值 = {B_out[2]} ≠ 0 '
                  f'⇒ **physics 确实在写 {OUTP}** ⇒ ④-4 成立')
        else:
            print(f'  B 组：Inputs 拉满 + pin Output=0 ⇒ 渲染用值仍是 0 '
                  f'⇒ **physics 不写 {OUTP}** ⇒ ④-4 在本模型**不成立**')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
