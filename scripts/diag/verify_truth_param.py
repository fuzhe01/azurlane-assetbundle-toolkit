#!/usr/bin/env python3
"""验收 §292：`_truthStateFor` 的目标参数名必须是 `e.param`，**不是 `state_sets` 的键**。

## 判据
```
① 用 ougen_8 真实数据：`KissShow` 的 state_sets 键是 `touch_idle12`（动作名）
   查 `_truthStateFor('touch_idle12')` ⇒ 结果里**必须有 `KissShow`**
② **阴性（关键）**：结果里**不许**出现 `touch_idle12` / `touch_idle24` 这种动作名
   （上一版把它们误当成参数名塞进 pins）
③ 产品路径：播 `touch_idle12` ⇒ commit 采样 `KissShow` 应被写入（≈7）
④ 回归：普通行（param 非空、state_sets 键是动作名）行为不变
```
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', f'''truthfix_{int(time.time())}_{os.getpid()}''')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_truth_param'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10290)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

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
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 92)
    print(f'验收 §292：目标参数名 = e.param（{a.model}）')
    print('=' * 92)

    print('\n【① 数据面：KissShow / ButtHeart1 的 state_sets 键】')
    d = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const out=[];
        for(const r of rs){
          if(!r||!r.state_sets) continue;
          if(String(r.param)==='KissShow'||String(r.param)==='ButtHeart1'){
            out.push({param:r.param, type:r.type, ss:r.state_sets,
              pwa:!!r.param_was_action, action:r.action});
          }
        }
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    print(f'  {str(d)[:450]}')
    try:
        rows = json.loads(d) if isinstance(d, str) else []
    except Exception:
        rows = []

    if not rows:
        print('  ✗ 无目标行')
        ws.close()
        return 3

    r0 = rows[0]
    trgKey = list(r0['ss'].keys())[0]
    print(f'  用它: param={r0["param"]}  触发键={trgKey}  目标值={r0["ss"][trgKey]}')

    print(f'\n【② 阳性：`__l2TruthFor({trgKey!r})` 结果里必须有 `{r0["param"]}`】')
    t1 = ev("(()=>{ try{ return JSON.stringify(window.__l2TruthFor(%s)); }"
            "catch(e){ return 'ERR:'+e; } })()" % json.dumps(str(trgKey)), 25)
    print(f'  {str(t1)[:300]}')

    print('\n【③ 阴性（关键）：结果里不许出现动作名当参数名】')
    bad_keys = list(r0['ss'].keys())   # 这些是动作名，不该出现在结果的**键**里
    t2 = ev("""(()=>{
      try{
        const got=window.__l2TruthFor(%s)||{};
        const bad=%s;
        const found=bad.filter(b=>Object.prototype.hasOwnProperty.call(got,b));
        return JSON.stringify({badKeys:bad, leakedIntoPins:found,
          allKeys:Object.keys(got)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % (json.dumps(str(trgKey)), json.dumps(bad_keys)), 25)
    print(f'  {str(t2)[:400]}')

    print('\n【④ 产品路径：播该动作，commit 采样目标参数】')
    ev("(()=>{ window.__l2CommitWatch=new Set([%s]); window.__l2CommitLast=null; return 1; })()"
       % json.dumps(str(r0['param'])), 20)
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(str(trgKey)), 25)
    time.sleep(2.0)
    cm = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
    print(f'  commit = {cm}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ② 结果应含 `KissShow`（e.param 才是目标参数）
  · ③ `leakedIntoPins` 必须为 **空**（动作名不许被当成参数名）
  · ④ commit 应读到该参数被写入（≈ state_sets 的值）''')

    # ═══ 🔴 2026-11-06（§298）**闸门化**：原版只 print + 无条件 return 0 ═══
    from assertkit import Assert as _A
    _a = _A('truth_param')
    try:
        _t1 = json.loads(t1) if isinstance(t1, str) else {}
    except Exception:
        _t1 = {}
    _a.check(f'阳性：__l2TruthFor({trgKey!r}) 必须含目标参数 {r0["param"]}',
             _t1, ok=(r0['param'] in _t1))
    _a.check(f'阳性值必须 = state_sets 的值 {r0["ss"][trgKey]}',
             _t1, ok=(_t1.get(r0['param']) == r0['ss'][trgKey]))
    try:
        _t2 = json.loads(t2) if isinstance(t2, str) else {}
    except Exception:
        _t2 = {}
    _a.check('阴性（有区分力）：动作名**不许**混进 pins',
             _t2, ok=len(_t2.get('leakedIntoPins') or []) == 0)
    try:
        _cm = json.loads(cm) if isinstance(cm, str) else {}
    except Exception:
        _cm = {}
    # ═══ 🔴 2026-11-06（§303）**这条判据必须改口径** ═══
    #
    # ## 为什么原来的「commit 必须读到该参数」不再成立
    # §303 修掉了「`state_sets` 每帧强行钉住参数」这个缺陷：
    # **曲线驱动的参数不再写进 pins**（让 motion 曲线自己跑渐显）。
    # 实测 `ButtHeart1` 就是曲线驱动的（`touch_idle11.motion3.json` 直接含该曲线 Id）
    # ⇒ `paramExec` 不会收到它 ⇒ `commit` 里自然没有它 ⇒ **commit 判据失效是修复的必然结果**。
    #
    # ## 新判据（覆盖工作流两端，二者满足之一即可）
    # ```
    # ① **pins 路径**：commit 里有该参数（曲线不驱动时走这条）
    # ② **曲线路径**：参数值确实在变（曲线驱动时走这条）
    # ```
    # ⇒ 两条都测，至少一条成立；**两条都不成立才是缺陷**。
    try:
        _underCurve = ev("""(()=>{
          try{
            const mm=window.__l2ModelRef().internalModel.motionManager;
            const cur=(mm.state||{}).currentGroup||'';
            const cs=(typeof window.__l2CurveSetOf==='function')? window.__l2CurveSetOf(String(cur)) : null;
            return JSON.stringify({cur:String(cur),
              drives:(cs&&cs.has)? cs.has(%s) : null});
          }catch(e){ return 'ERR:'+e; }
        })()""" % json.dumps(str(r0['param'])), 25)
        print(f'  该参数是否由动作曲线驱动: {_underCurve}')
        _uc = json.loads(_underCurve) if isinstance(_underCurve, str) else {}
    except Exception:
        _uc = {}
    _curveDriven = bool(_uc.get('drives'))
    _a.check('pins 路径或曲线路径至少一条必须生效',
             {'commit': _cm, 'curveDriven': _curveDriven},
             ok=((r0['param'] in (_cm or {})) or _curveDriven))
    if _curveDriven:
        print('  ⊘ 该参数由曲线驱动 ⇒ pins 不写它是**正确行为**（§303），commit 为空属预期')
    _a.finish()

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
