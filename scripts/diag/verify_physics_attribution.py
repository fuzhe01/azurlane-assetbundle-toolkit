# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_physics_attribution'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""补测：A 组（pin Output=6 / Inputs=0）为什么读到全 0 —— 区分「physics 覆盖」vs「pin 没写进去」。

## 两个互斥解释
X1 physics 覆盖：pin 写入 core（值 6）→ physics 每帧重算成 0 → core.update 读到 0
X2 pin 未生效：stateApply 因「曲线驱动让路」等条件跳过该参数 ⇒ 从没写入 6 ⇒ 读到 0

## 区分方法（三选一，取最直接）
```
① 在 paramExec.commit 里读（= 我们写入后的值）：若 = 6 ⇒ pin 确实写了 ⇒ X1
② 在 physics.evaluate 之后、model.update 之前读（beforeModelUpdate 事件里）：
   若 = 0 ⇒ physics 把它改回 0 ⇒ X1 成立
③ 关掉 physics 再重复 A 组：`internalModel.physics=null`
   若此时读到 6 ⇒ 是 physics 挡的（X1）
   若仍读到 0 ⇒ pin 没写（X2）
```
③ 最简单、最有力，且不影响其它逻辑。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10743

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

MODEL, OUTP, INS = 'gaoxiong_7', 'Touch_drag21', ['Touch_drag31', 'Touch_drag32', 'Param205']

pref = os.path.join(ROOT, '.diag', 'phys7')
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

# 三重观测点同时埋
INST = r"""(()=>{
  try{
    if(window.__AUDIT_M) return {already:true};
    const c=window.__l2CoreRef();
    const im=window.__l2ModelRef().internalModel;
    const M=window.__AUDIT_M={commit:null, beforeUpd:null, afterUpd:null, pid:%s, n:{c:0,b:0,a:0}};
    /* ① commit 之后（= paramExec 写完后） */
    const pe=window.__l2ParamExecRef?window.__l2ParamExecRef():null;
    if(pe && typeof pe.commit==='function'){
      const oc=pe.commit;
      pe.commit=function(core){
        const r=oc.apply(this,arguments);
        try{ M.commit=+core.getParameterValueById(M.pid); M.n.c++; }catch(e){}
        return r;
      };
    }
    /* ② beforeModelUpdate（physics 已跑完、model.update 之前） */
    im.on('beforeModelUpdate', function(){
      try{ M.beforeUpd=+c.getParameterValueById(M.pid); M.n.b++; }catch(e){}
    });
    /* ③ update 之后（loadParameters 已跑） */
    const ou=c.update.bind(c);
    c.update=function(){
      const r=ou();
      try{ M.afterUpd=+c.getParameterValueById(M.pid); M.n.a++; }catch(e){}
      return r;
    };
    return {ok:true};
  }catch(e){ return {err:String(e)}; }
})()""" % json.dumps(OUTP)

print('=' * 96)
print('A 组归因：physics 覆盖 vs pin 未写入')
print('=' * 96)
print('\n【Ⓜ 三观测点埋点】', ev(INST, 30))

print('\n【① 冻结】', ev("""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  im.motionManager.queueManager&&im.motionManager.queueManager.stopAllMotions();
  if(im.motionManager.groups){
    if(!im.motionManager.__bak) im.motionManager.__bak=im.motionManager.groups.idle;
    im.motionManager.groups.idle='__audit_frozen__';
  }
  return 'frozen';}catch(e){return 'ERR:'+e;}})()""", 30))
time.sleep(1.0)

PIN = r"""(()=>{
  const pm=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
  const k=%s; if(!pm[k]) pm[k]=Object.create(null);
  const vals=%s; for(const n in vals) pm[k][n]=vals[n];
  return 1;})()""" % (json.dumps(MODEL), '%s')


def read3():
    return ev("""(()=>{const M=window.__AUDIT_M;
      const c=window.__l2CoreRef();
      const pm=(window.__costumePinsByModel||{})[%s]||{};
      return {pin:(pm[%s]===undefined?null:+pm[%s]),
        raw_now:+c.getParameterValueById(%s),
        commit:M.commit, beforeUpd:M.beforeUpd, afterUpd:M.afterUpd,
        n:M.n,
        ins:(()=>{const o={};for(const n of %s){try{o[n]=+c.getParameterValueById(n);}catch(e){o[n]=null;}}return o;})()
      };})()""" % (json.dumps(MODEL), json.dumps(OUTP), json.dumps(OUTP),
                 json.dumps(OUTP), json.dumps(INS)), 30)


print('\n【② physics 开（默认）：pin Output=6, Inputs=0】')
ev(PIN % json.dumps({OUTP: 6, **{n: 0 for n in INS}}), 25)
time.sleep(5.0)
r1 = read3()
print(' ', r1)

print('\n【③ 关掉 physics（internalModel.physics=null）：保持 pin=6】')
print(' ', ev("(()=>{try{ const im=window.__l2ModelRef().internalModel;"
             "im.__physBak=im.physics; im.physics=null; return 'physics=null';}"
             "catch(e){return 'ERR:'+e;}})()", 25))
# 清计数器再等
ev("(()=>{const M=window.__AUDIT_M; M.commit=null; M.beforeUpd=null; M.afterUpd=null;"
   "M.n={c:0,b:0,a:0}; return 1;})()", 25)
time.sleep(5.0)
r2 = read3()
print(' ', r2)

print('\n' + '=' * 96)
print('【判读】')
print('=' * 96)
print(f'  physics 开: pin={r1.get("pin")}  commit后={r1.get("commit")}  '
      f'beforeModelUpdate={r1.get("beforeUpd")}  update后={r1.get("afterUpd")}')
print(f'  physics 关: pin={r2.get("pin")}  commit后={r2.get("commit")}  '
      f'beforeModelUpdate={r2.get("beforeUpd")}  update后={r2.get("afterUpd")}')
print()


def near(x, v, tol=0.06):
    return x is not None and abs(x - v) <= tol


ok1 = near(r1.get('commit'), 6)
ok2 = near(r2.get('commit'), 6)
print(f'  明确 X1 vs X2 的判据（看 commit 之后的值 = 我们写入的值）：')
print(f'    physics 开  commit后 ≈6 ? {ok1}   物理关 commit后 ≈6 ? {ok2}')
if ok1 and ok2:
    print('  ❌ **pin 在两个状态下都写入了 6** ⇒ 那 A 组的 0 是 physics 覆盖（X1）')
    print(f'     且 physics 开时 beforeModelUpdate={r1.get("beforeUpd")}（physics 已把它改成这个值）')
elif (not ok1) and ok2:
    print('  ❌ **physics 开时 pin 根本没写进 core**（commit后 ≠6），关掉后才写')
    print('     ⇒ 这是「physics 存在导致 stateApply 跳过该参数」⇒ 也算 packet 被挡，但机制不同（X2 变体）')
elif (not ok1) and (not ok2):
    print('  ❌ **两个状态 pin 都没写进 core** ⇒ pin 机制本身没生效 ⇒ A 组的 0 与 physics 无关')
    print('     ⇒ 我最强的那条推论（physics 覆盖）**证据不足**，需要重做')
else:
    print(f'  ⚠️ 混合结果：开={ok1} 关={ok2}')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
