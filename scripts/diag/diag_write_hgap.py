#!/usr/bin/env python3
"""量化「结构性鸿沟」：`paramExec.commit` 每帧无条件写，与真源的「值达目标就不写」差多少。

## 真源（`live2ddrag.lua:820-830`，逐字）
```lua
if slot0._parameterUpdateFlag and slot0.parameterValue ~= slot0.parameterTargetValue then
    if math.abs(parameterValue - parameterTargetValue) < 0.05 then
        slot0:setParameterValue(slot0.parameterTargetValue)      -- 到达 ⇒ 写一次就够
    elseif slot0.parameterSmoothTime and slot0.parameterSmoothTime > 0 then
        slot3, slot4 = CustomSmoothValue(...)                    -- 平滑推进
        slot0:setParameterValue(slot3, slot4)
    else
        slot0:setParameterValue(slot0.parameterTargetValue, 0)
    end
end
-- ★ `parameterValue == parameterTargetValue` 时**整段不执行** ⇒ 不写
```

## 本页（`index.html:7512-7531`）
```js
if(_delayGate(pid)) continue;
let v=c.val;
... 夹紧 ...
core.setParameterValueById(pid, v);        // ★ 无条件写，没有「已达目标」门
```

## 本脚本量化的三件事
```
① 每帧有多少个参数被 commit 写入（cells.size）
② 其中「写入值 == core 当前值」的比例（= 真源会**跳过**的）
③ 这些「多余的写」里，有多少是**压过了 motion 曲线**的
   （判据：该参数在当前动作的曲线表里 ⇒ 曲线本该有机会写它）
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
PREF = os.path.join(ROOT, '.diag', 'hgap')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10440)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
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
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=150):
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
    print(f'量化「每帧无条件写」与真源「值达目标就不写」的差距（{a.model}）')
    print('=' * 92)

    # 装钩子：记录 commit 每帧写了哪些参数、写入值、写入前的值
    print('\n【① 装 commit 观测钩子】')
    ev("""(()=>{
      try{
        window.__l2H0={frames:0, writes:0, redundant:0, perParam:{}, samples:[]};
        const pe=window.__l2ParamExecRef();
        if(!pe) return 'no-paramExec';
        const cw=pe.commit;
        const core=window.__l2CoreRef();
        const pid2ix=(p)=>{ try{ return core.getParameterIndex(p); }catch(e){ return -1; } };
        pe.commit=(c)=>{
          const before={};
          for(const [k,v] of pe.cells){
            const ix=pid2ix(k);
            if(ix>=0){ try{ before[k]=+c.getParameterValueByIndex(ix); }catch(e){} }
          }
          cw(c);
          const H=window.__l2H0;
          H.frames++;
          const per=H.perParam;
          for(const [k,v] of Object.fromEntries(Object.entries(before))){
            H.writes++;
            const b=v, t=before[k];
          }
          /* 用 commit 后的快照（lastSnap）比：cell.val 是写入目标 */
          const sn=pe.getLast();
          for(const k in sn){
            const wv=sn[k].val, bv=before[k];
            H.writes++;
            per[k]=per[k]||{n:0,red:0};
            per[k].n++;
            if(typeof bv==='number' && Math.abs(wv-bv)<1e-6){ H.redundant++; per[k].red++; }
            if(H.samples.length<40) H.samples.push({p:k, want:wv, was:bv});
          }
        };
        return 'hooked';
      }catch(e){ return 'ERR:'+e; }
    })()""", 40)
    print('  ' + str(ev("(()=>{ try{ return String(window.__l2H0?'hooked':'no'); }catch(e){ return 'ERR'; } })()", 20)))

    for tag, g in (('idle', 'idle'), ('touch_idle11', 'touch_idle11'), ('idle9', 'idle9')):
        print(f'\n【② 播 {tag} 采样 3 秒】')
        ev("(()=>{ try{ window.__l2H0={frames:0,writes:0,redundant:0,perParam:{},samples:[]}; }catch(e){} return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(g), 25)
        time.sleep(3.0)
        r = ev("""(()=>{
          try{
            const H=window.__l2H0||{};
            const per=H.perParam||{};
            const top=Object.keys(per).map(k=>({p:k, n:per[k].n, red:per[k].red}))
              .sort((x,y)=>y.n-x.n).slice(0,12);
            return JSON.stringify({frames:H.frames, writes:H.writes,
              redundant:H.redundant, top:top, samples:(H.samples||[]).slice(0,10)});
          }catch(e){ return 'ERR:'+e; }
        })()""", 40)
        d = {}
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        w = d.get('writes') or 0
        rd = d.get('redundant') or 0
        pct = (rd / w * 100) if w else 0
        print(f'  帧数={d.get("frames")}  写入次数={w}  **多余写={rd}（{pct:.1f}%）**')
        print(f'  按参数 top:')
        for x in (d.get('top') or []):
            print(f'    {x["p"]:<16} 写{x["n"]:>5} 其中多余 {x["red"]}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 「多余写」= 写入值与 core 当前值已经相同 ⇒ **真源会整段跳过**
  · 占比越高，说明我们每帧在做大量真源不会做的写
  · 这些多余写会：
      (a) 覆盖 motion 曲线（曲线在 P_BASE 层，被 P_STATE/其它层压掉）
      (b) 让 `savedParameters` 快照固化（影响 `loadParameters` 复原）
  · 若某参数 100% 都是多余写 ⇒ 它是"钉死"的，正是用户报的现象''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
