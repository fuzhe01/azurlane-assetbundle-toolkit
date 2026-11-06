#!/usr/bin/env python3
"""诊断用户报的第 1 条：「idle 一只鞋」。

## 已知线索（前面已查清）
```
`ShoseOff` 是 ougen_8 里**唯一**和鞋有关的参数（582 个参数里）
  range=[0,1]  start_value=0  ignore_react=1  kind=circle
曲线驱动情况：
  idle2  驱动 ShoseOff（曲线恒 0：[0,0,0,4,0]）
  idle   驱动 ShoseOff（曲线恒 0：[0,0,0,8,0]）
  idle9  **不驱动**
  idle3  **不驱动**
```
## 本脚本要判死的
```
A) 是「`ShoseOff` 被写成中间值（约 0.5）」吗？ → 那会出现「一只鞋」
B) 是「切到不驱动它的待机组时，值停留在上一个组的残留」吗？
C) 还是「鞋的可见性由 drawable opacity 而不是 ShoseOff 决定」？
```
⇒ 三种都测：对比 `idle` 与 `idle9` 下 `ShoseOff` 的值 + 鞋类 drawable 的 opacity。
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
PREF = os.path.join(ROOT, '.diag', 'oneshoe')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10394)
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
    print(f'诊断「idle 一只鞋」（{a.model}）')
    print('=' * 92)

    # 先找出 ShoseOff 驱动哪些 drawable
    print('\n【① ShoseOff 驱动哪些 drawable（min→max 差分）】')
    r0 = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex('ShoseOff');
        if(pi<0) return JSON.stringify({exists:false});
        const lo=c.getParameterMinimumValue(pi), hi=c.getParameterMaximumValue(pi);
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(c.getDrawableId(i)); }catch(e){ names.push('#'+i); } }
        const snap=(v)=>{ c.setParameterValueByIndex(pi,v); c.update();
          const o=[]; for(let i=0;i<n;i++) o.push(+c.getDrawableOpacity(i).toFixed(4)); return o; };
        const A=snap(lo), B=snap(hi);
        const out=[];
        for(let i=0;i<n;i++) if(Math.abs(A[i]-B[i])>0.01)
          out.push({idx:i, name:names[i], atLo:A[i], atHi:B[i]});
        /* 值 0.5 也是关键：可能只有一只鞋在中间态可见 */
        const M=snap((lo+hi)/2);
        const mid=[];
        for(let i=0;i<n;i++) if(Math.abs(M[i]-A[i])>0.01 || Math.abs(M[i]-B[i])>0.01)
          mid.push({idx:i, name:names[i], atMid:M[i]});
        c.setParameterValueByIndex(pi,c.getParameterDefaultValue(pi)); c.update();
        return JSON.stringify({exists:true, lo:+lo, hi:+hi, n:n,
          driven:out, midDiff:mid});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""", 70)
    d0 = {}
    try:
        d0 = json.loads(r0) if isinstance(r0, str) else {}
    except Exception:
        d0 = {}
    print(f'  参数存在={d0.get("exists")} range=[{d0.get("lo")},{d0.get("hi")}]')
    print(f'  受驱动 drawable: {len(d0.get("driven") or [])} 个')
    for x in (d0.get('driven') or [])[:10]:
        print(f'    {x}')
    print(f'  值=0.5 时与两端都不同的: {len(d0.get("midDiff") or [])} 个')
    for x in (d0.get('midDiff') or [])[:10]:
        print(f'    {x}')

    # ② 各待机组下 ShoseOff 的值 + 那些 drawable 的 opacity
    driven = [x['idx'] for x in (d0.get('driven') or [])]
    JS = """(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex('ShoseOff');
        const v=(pi>=0)? +c.getParameterValueByIndex(pi).toFixed(4) : null;
        const o=[]; for(const i of %s){ try{ o.push(+c.getDrawableOpacity(i).toFixed(3)); }catch(e){} }
        /* 当前组 + 该组的曲线是否驱动 ShoseOff */
        const mm=window.__l2ModelRef().internalModel.motionManager;
        const cur=(mm.state||{}).currentGroup||'';
        const cs=(typeof window.__l2CurveSetOf==='function')? window.__l2CurveSetOf(String(cur)) : null;
        const drives=(cs&&cs.has)? cs.has('ShoseOff') : null;
        const as=(window.__actionStatePinsByModel||{})['%s']||{};
        const pin=(as['ShoseOff']!==undefined)? as['ShoseOff'] : null;
        /* 写入拒绝原因（如果有） */
        const rej = window.__l2RejectLog && window.__l2RejectLog['ShoseOff'] ? window.__l2RejectLog['ShoseOff'] : null;
        return JSON.stringify({v:v, opac:o, cur:String(cur), drives:drives,
          pin:pin, rej:rej});
      }catch(e){ return 'ERR:'+e; }
    })()""" % (json.dumps(driven), a.model)

    def snap(tag):
        r = ev(JS, 30)
        print(f'  {tag:<22} {str(r)[:280]}')
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    print('\n【② 各待机组对比】')
    for g in ('idle', 'idle2', 'idle9', 'idle3'):
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
           % json.dumps(g), 25)
        time.sleep(2.4)
        snap(f'{g} +2.4s')
        time.sleep(1.6)
        snap(f'{g} +4s')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若某个待机组下 ShoseOff 的值落在 (0,1) 中间 ⇒ 就是「一只鞋」的直接原因
  · 若驱动 drawable 在值 0 时**只有一只**可见（另一只 opacity=0）⇒ 缺陷在 drawable 层
  · 若 `drives=false`（该组曲线不驱动）而值 ≠ default ⇒ 残留问题
  · 若 `pin` 有值 ⇒ state_sets 把鞋钉住了''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
