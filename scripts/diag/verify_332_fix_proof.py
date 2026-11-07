# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_332_fix_proof'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""证明 §332 复写器改成 `.val` 后能否真的压过 physics（这决定 §332 是"部分生效"还是"完全无效"）。

## 已知根因（已实测）
```
L9381: core.setParameterValueById(nm, want)   ← want = _last[nm] = {val,prio,blend} **对象**
vendor: maximumValues[ix] < value  → 对象与数字比较恒 false ⇒ 不夹紧
        this._parameterValues[ix] = value   ← Float32Array 赋对象 ⇒ 静默 NaN/0，**无异常**
⇒ overWrites 计数在涨（12/18），但**一次都没真正写进去** ⇒ overErr=null 是假绿灯
```

## 本脚本判据（手工按正确形态写，绕过页面的坏代码）
```
A 组（physics 开）：在 beforeModelUpdate 里写 `.val`（数字 4）
  · core.update 入口读到 4 ⇒ 修法有效
  · 仍读到 0              ⇒ physics 优先级更高，复写器这个"落点"本身不成立
B 组（physics 关）：同样写 4，必须读到 4（证明写入通道本身没问题）
C 组（阴性）：不写，应读到 physics 算出的 0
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
CDP = 10752

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

MODEL, OUTP, INS = 'gaoxiong_7', 'Touch_drag21', ['Touch_drag31', 'Touch_drag32', 'Param205']

pref = os.path.join(ROOT, '.diag', 'audit332c')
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
                return {'__EXC': str(det.get('description') or '')[:220]}
            return r.get('result', {}).get('value')
    return None


for _ in range(90):
    time.sleep(0.8)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "const c=window.__l2CoreRef?window.__l2CoreRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel&&c);})()", 25) is True:
        break
time.sleep(3.5)

print('=' * 96)
print('§332 修法验证：在 beforeModelUpdate 写 `.val`（数字），能否压过 physics')
print('=' * 96)

# 冻结动作，避免曲线污染
print('\n【冻结】', ev("""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  im.motionManager.queueManager&&im.motionManager.queueManager.stopAllMotions();
  if(im.motionManager.groups){ if(!im.motionManager.__bak) im.motionManager.__bak=im.motionManager.groups.idle;
    im.motionManager.groups.idle='__audit_frozen__'; }
  return 'frozen';}catch(e){return 'ERR:'+e;}})()""", 30))
time.sleep(1.0)

# 埋点：core.update 入口读数 + 一个可控的"正确复写器"
INST = r"""(()=>{
  const c=window.__l2CoreRef(); const im=window.__l2ModelRef().internalModel;
  const A=window.__AUDIT_F={mode:'off', want:4, vals:[], n:0};
  /* 正确形态的复写器：写数字，不是对象 */
  im.on('beforeModelUpdate', ()=>{
    if(A.mode!=='on') return;
    try{ c.setParameterValueById(%s, A.want); A.writes=(A.writes||0)+1; }catch(e){}
  });
  const ou=c.update.bind(c);
  c.update=function(){ const r=ou();
    try{ A.n++; if(A.vals.length<400) A.vals.push(+c.getParameterValueById(%s)); }catch(e){}
    return r; };
  return {ok:true};
})()""" % (json.dumps(OUTP), json.dumps(OUTP))
print(' 埋点:', ev(INST, 30))

# pin 到 4 让 paramExec 也有意图（模拟真实场景）
print('\n【pin=4】', ev("""(()=>{
  const pm=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
  const k=%s; if(!pm[k]) pm[k]=Object.create(null);
  pm[k][%s]=4; for(const n of %s) pm[k][n]=0; return 1;})()"""
    % (json.dumps(MODEL), json.dumps(OUTP), json.dumps(INS)), 25))
time.sleep(2.0)


def stat(tag, n=40):
    r = ev("""(()=>{const A=window.__AUDIT_F;
      const a=A.vals.slice(-%d);
      if(!a.length) return {n:0};
      return {n:a.length, min:Math.min.apply(null,a), max:Math.max.apply(null,a),
        last:a[a.length-1], writes:(A.writes||0), mode:A.mode,
        distinct:Array.from(new Set(a.map(x=>+x.toFixed(2)))).slice(0,6)};
    })()""" % n, 30)
    print(f'  [{tag}] {json.dumps(r, ensure_ascii=False)}')
    return r


print('\n【C 组：复写器 off（阴性）⇒ 应读到 physics 的 0】')
ev("(()=>{window.__AUDIT_F.mode='off'; window.__AUDIT_F.vals=[]; return 1;})()", 25)
time.sleep(1.5)
c1 = stat('C off')

print('\n【A 组：复写器 on（写数字 4），physics 开】')
ev("(()=>{window.__AUDIT_F.mode='on'; window.__AUDIT_F.want=4; window.__AUDIT_F.vals=[]; return 1;})()", 25)
time.sleep(1.5)
a1 = stat('A on/physics开')

print('\n【B 组：关 physics，复写器仍 on】')
print(' ', ev("(()=>{try{ const im=window.__l2ModelRef().internalModel;"
             "im.__pb=im.physics; im.physics=null; return 'physics=null';}catch(e){return 'ERR';}})()", 25))
ev("(()=>{window.__AUDIT_F.vals=[]; return 1;})()", 25)
time.sleep(1.5)
b1 = stat('B on/physics关')

print('\n【② 恢复 physics】', ev("(()=>{try{ const im=window.__l2ModelRef().internalModel;"
                            "if(im.__pb){ im.physics=im.__pb; return 'restored'; } return 'no-bak';}"
                            "catch(e){return 'ERR';}})()", 25))

print('\n' + '=' * 96)
print('【判读】')
print('=' * 96)
print(f'  C（复写 off, physics 开）: last={c1.get("last")} 〔期望 ≈0〕')
print(f'  A（复写 on，physics 开）  : last={a1.get("last")} 〔若 ≈4 ⇒ 修法有效；若 ≈0 ⇒ 落点不成立〕')
print(f'  B（复写 on，physics 关）  : last={b1.get("last")} 〔期望 ≈4，证明写通道本身没问题〕')
print()
okB = b1.get('last') is not None and abs(b1['last'] - 4) < 0.08
okA = a1.get('last') is not None and abs(a1['last'] - 4) < 0.08
okC = c1.get('last') is not None and abs(c1['last']) < 0.08
print(f'  阴性 C 成立（读到 physics 的 0）: {okC}')
print(f'  通道 B 成立（关物理能写进 4）   : {okB}')
if not okB:
    print('  ⚠️ 通道本身不成立 ⇒ 本测法无效，结论作废')
elif okA:
    print('  ✅ **改成 .val 后复写有效** ⇒ §332 只差 `want.val` 一处')
else:
    print('  ❌ **落点不成立**：physics 开时即使正确写 4 也被压回 0')
    print('     ⇒ 需查 physics 是否在 beforeModelUpdate **之后**还有一次写入（不该有）')
    print('     ⇒ 或 _pinT/_frz 之后又被 stateApply 覆盖（顺序问题）')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
