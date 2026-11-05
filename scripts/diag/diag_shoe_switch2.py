#!/usr/bin/env python3
"""定位「右脚鞋」的开关参数 —— **分批版**（避免单次调用超时）。

## 上一版为什么失败
```
582 个参数 × 2 值 × c.update()（每个 update 要重算 842 个 drawable）
⇒ 单次 Runtime.evaluate 超过 180s，返回 __EXC 超时 ⇒ 全部字段 None
```
## 本版做法
```
按 60 个参数一批，分 10 批发请求，每批只返回「命中」的参数
最后汇总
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
PREF = os.path.join(ROOT, '.diag', 'shoe7')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

TARGETS = ['ArtMesh838', 'ArtMesh845', 'ArtMesh834', 'ArtMesh841', 'ArtMesh677',
           'ArtMesh817', 'ArtMesh514', 'ArtMesh806', 'ArtMesh235']

BATCH = """(()=>{
  try{
    const c=window.__l2ModelRef().internalModel.coreModel;
    const n=c.getDrawableCount();
    const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
    const T=%s;
    const ti=T.map(nm=>names.indexOf(nm)).filter(x=>x>=0);
    const base0=ti.map(i=>+c.getDrawableOpacity(i).toFixed(3));
    const np=c.getParameterCount();
    const from=%d, to=Math.min(%d, np);
    const hits=[];
    for(let p=from;p<to;p++){
      let pn=''; try{ pn=String(c.getParameterId(p)); }catch(e){ continue; }
      const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
      const def=c.getParameterDefaultValue(p);
      if(hi<=lo) continue;
      const chg=[];
      for(const v of [lo,hi]){
        c.setParameterValueByIndex(p,v); c.update();
        for(let k=0;k<ti.length;k++){
          const o=+c.getDrawableOpacity(ti[k]);
          if(Math.abs(o-base0[k])>0.05) chg.push({draw:T[k], at:+v.toFixed(3), op:+o.toFixed(3)});
        }
      }
      c.setParameterValueByIndex(p,def); c.update();
      if(chg.length) hits.push({param:pn, range:[+lo.toFixed(3),+hi.toFixed(3)],
        def:+def.toFixed(3), changes:chg.slice(0,8)});
    }
    return JSON.stringify({from:from, to:to, np:np, base0:base0, hits:hits});
  }catch(e){ return 'ERR:'+e; }
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10408)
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
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=200):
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
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 0; })()", 25)
    time.sleep(2.5)

    print('=' * 92)
    print(f'定位「右脚鞋」开关参数 · 分批扫描（{a.model}）')
    print('=' * 92)
    print(f'  目标: {TARGETS}')

    np_all = ev("(()=>{ try{ return window.__l2ModelRef().internalModel.coreModel"
                ".getParameterCount(); }catch(e){ return -1; } })()", 25)
    print(f'  参数总数: {np_all}')
    if not isinstance(np_all, int) or np_all <= 0:
        print('  ✗ 拿不到参数数')
        return 3

    allhits = {}
    step = 60
    for s in range(0, np_all, step):
        e_ = min(s + step, np_all)
        r = ev(BATCH % (json.dumps(TARGETS), s, e_), 200)
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        if not d or d.get('hits') is None:
            print(f'  批 [{s},{e_}) 失败: {str(r)[:120]}')
            continue
        if s == 0:
            print(f'  基线 opacity = {d.get("base0")}')
        for h in d['hits']:
            allhits[h['param']] = h
        print(f'  批 [{s},{e_}) 完成，累计命中 {len(allhits)}')

    print(f'\n  ⇒ 能改变这些图元的参数共 **{len(allhits)}** 个:')
    for pn, h in sorted(allhits.items()):
        print(f'\n    {pn}  range={h["range"]} def={h["def"]}')
        for c_ in (h.get('changes') or []):
            print(f'       {c_}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
