"""§334 复核：NaN 是否真消失 + 复写器是否真生效 + 监听器身份表。

## 判据（全部落在 raw Float32Array，不过 JSON.stringify）
```
⓪ 仪器：c._model.parameters.values 可读；白名单已加载
① pin=4 ⇒ 白名单参数原始值必须是**有限数字**（扫描 Number.isNaN + isFinite）
② 同时读 core.update 入口值 ⇒ 必须 ≈4（证明压过 physics）
③ 对照参数必须保持正常（不是 NaN）
④ .val 提取对**所有白名单参数**成立（逐个检查 getLast()[nm] 是否都有 .val）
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
CDP = 10760

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

CASES = [('gaoxiong_7', 'Touch_drag21', 'Touch_drag19', 10760),
         ('qiershazhi_2', 'touch_drag1', 'touch_drag9', 10761)]


# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_334_final'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
def run(model, whitelist, ctrl, cdp):
    pref = os.path.join(ROOT, '.diag', f'a334_{cdp}')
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
                        f'--remote-debugging-port={cdp}', '--remote-allow-origins=*',
                        f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--disable-background-timer-throttling',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship={model}'
                        f'&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{cdp}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return {'err': 'no cdp'}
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
    out = {'model': model, 'wl': whitelist}

    # ⓪ 监听器身份表（含 __l2PhysOverRef 是否影响枚举）
    out['listeners'] = ev("""(()=>{
      const im=window.__l2ModelRef().internalModel;
      const st=im._events||{};
      const res={};
      for(const k of Object.keys(st)){
        const v=st[k]; const arr=Array.isArray(v)?v:[v];
        res[k]={n:arr.length, names:arr.map(f=>{
          try{
            if(window.__l2PhysOverRef && f===window.__l2PhysOverRef()) return 'PHYS_OVER';
            if(f&&f.name) return f.name;
            return 'anon';
          }catch(e){ return '?'; }
        })};
      }
      return {events:res, physOverRefWorks:(typeof window.__l2PhysOverRef==='function')};
    })()""", 30)
    print(f'\n=== {model} ===')
    print('  监听器:', json.dumps(out['listeners'], ensure_ascii=False))

    # ① .val 提取对所有白名单成立
    print('  【⓪b pin=4 后检查 getLast 形态】')
    print('  ', ev("""(()=>{
      const pm=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
      const k=%s; if(!pm[k]) pm[k]=Object.create(null);
      for(const n of %s) pm[k][n]=4;
      return 1;})()""" % (json.dumps(model), json.dumps(whitelist)), 25))
    time.sleep(2.0)

    out['getLastShape'] = ev("""(()=>{
      const pe=window.__l2ParamExecRef?window.__l2ParamExecRef():null;
      const L=pe&&pe.getLast?pe.getLast():null;
      const res={};
      for(const nm of %s){
        const w=L?L[nm]:undefined;
        res[nm]= w===undefined? 'MISSING'
              : (typeof w==='object'? ('obj{val:'+w.val+',prio:'+w.prio+'}')
                 : ('raw:'+w));
      }
      return res;
    })()""" % json.dumps(whitelist), 30)
    print('  ', json.dumps(out['getLastShape'], ensure_ascii=False))

    # ② raw Float32Array + core.update 入口
    out['probe'] = ev("""(()=>{
      const c=window.__l2CoreRef();
      const pids=%s, ctrl=%s;
      const A=window.__A334={raw:[], upd:[], n:0};
      const ou=c.update.bind(c);
      c.update=function(){
        try{
          const arr=c._model.parameters.values;
          const row={};
          for(const p of pids){
            const ix=c.getParameterIndex(p);
            const v=arr[ix];
            row[p]={v:(Number.isNaN(v)? 'NaN' : +v.toFixed(3)), isNan:Number.isNaN(v), type:typeof v};
          }
          const ix2=c.getParameterIndex(ctrl);
          row['_ctrl']={v:(Number.isNaN(arr[ix2])?'NaN':+arr[ix2].toFixed(3)), isNan:Number.isNaN(arr[ix2])};
          A.n++;
          if(A.raw.length<200) A.raw.push(row);
        }catch(e){}
        return ou();
      };
      return {ok:true};
    })()""" % (json.dumps(whitelist), json.dumps(ctrl)), 30)
    print('   埋点:', out['probe'])
    time.sleep(2.5)

    out['result'] = ev("""(()=>{
      const A=window.__A334;
      const tail=A.raw.slice(-8);
      const namesInTail=tail.length? Object.keys(tail[0]).filter(k=>k!=='_ctrl'):[];
      const nanCount={};
      for(const nm of namesInTail){
        nanCount[nm]=tail.filter(r=>r[nm]&&r[nm].isNan).length;
      }
      const ctrlNan=tail.filter(r=>r['_ctrl']&&r['_ctrl'].isNan).length;
      const lastVals={};
      for(const nm of namesInTail) lastVals[nm]=tail.length?tail[tail.length-1][nm].v:null;
      return {frames:A.n, nanCount:nanCount, ctrlNan:ctrlNan, lastVals:lastVals,
        overW:(window.__l2PhysOverWrites||0), overErr:(window.__l2PhysOverErr||null),
        tailVals:tail.map(r=>{const o={};for(const k in r){o[k]=r[k].v;}return o;}).slice(-4)};
    })()""", 30)
    print('   结果:', json.dumps(out['result'], ensure_ascii=False, indent=1))
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out


print('=' * 96)
print('§334 复核：NaN 消失？复写生效？')
print('=' * 96)
res = []
for m, wl, ctrl, cdp in CASES:
    res.append(run(m, [wl], ctrl, cdp))

print('\n' + '=' * 96)
print('【汇总】')
print('=' * 96)
for r in res:
    print(f'\n{r["model"]}:')
    rr = r.get('result') or {}
    print(f'  NaN 计数: {rr.get("nanCount")}   对照 NaN: {rr.get("ctrlNan")}')
    print(f'  末帧值: {rr.get("lastVals")}')
    print(f'  overW={rr.get("overW")} overErr={rr.get("overErr")}')
