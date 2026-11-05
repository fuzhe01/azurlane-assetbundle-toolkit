#!/usr/bin/env python3
"""「一只鞋」根因定位：找出驱动 `ArtMesh838/845/834/841/677` 这些**隐藏鞋件**的参数。

## 已确证的证据链
```
① ShoseOff 不是元凶：4 个待机组下值都是 0、pin=null，且它控制的是 x∈[-2.45,-0.4] 的 6 个图元
② 脚部有 72 个可见图元，聚左右两簇 ⇒ 两处都有建模
③ 左簇鞋本体 `ArtMesh235` **op=1（可见）**
   右簇最大的三块 `ArtMesh838(4.8x6.93)` / `ArtMesh845` / `ArtMesh834` **全部 op=0（隐藏）**
⇒ 「一只鞋」= 右脚的鞋件被某个参数关掉了
```
## 本脚本
```
扫描全部 582 个参数，对每个参数做「min→max 差分」，
找出能让 ArtMesh838/845/834 从 0 变到 1 的那个（或那几个）参数。
⇒ 那个参数就是「右脚鞋」的开关，它现在的值错了（在 idle 下应该显示却没显示）。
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
PREF = os.path.join(ROOT, '.diag', 'oneshoe6')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

TARGETS = ['ArtMesh838', 'ArtMesh845', 'ArtMesh834', 'ArtMesh841', 'ArtMesh677',
           'ArtMesh817', 'ArtMesh514', 'ArtMesh806']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10406)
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
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=180):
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
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.5)

    print('=' * 92)
    print(f'定位「右脚鞋」的开关参数（{a.model}）')
    print('=' * 92)
    print(f'  目标图元: {TARGETS}')

    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const np=c.getParameterCount();
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
        const T=%s;
        const ti=T.map(nm=>names.indexOf(nm)).filter(x=>x>=0);
        /* 基线 opacity */
        const base0=ti.map(i=>+c.getDrawableOpacity(i).toFixed(3));
        const hits=[];
        for(let p=0;p<np;p++){
          let pn=''; try{ pn=String(c.getParameterId(p)); }catch(e){ continue; }
          const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
          const def=c.getParameterDefaultValue(p);
          if(hi<=lo) continue;
          /* 只测两端 + 中间 */
          const chg=[];
          /* ⚠️ 只测两端：582 参数 × 3 值 × c.update() 会超时（实测 180s 跑不完）
             ⇒ 两端足够判「该参数能否改变这个图元的可见性」 */
          for(const v of [lo,hi]){
            c.setParameterValueByIndex(p,v); c.update();
            for(let k=0;k<ti.length;k++){
              const o=+c.getDrawableOpacity(ti[k]);
              if(Math.abs(o-base0[k])>0.05){
                chg.push({draw:T[k], at:+v.toFixed(3), op:+o.toFixed(3)});
              }
            }
          }
          c.setParameterValueByIndex(p,def); c.update();
          if(chg.length) hits.push({param:pn, range:[+lo.toFixed(3),+hi.toFixed(3)],
            def:+def.toFixed(3), changes:chg.slice(0,8)});
        }
        /* 恢复 */
        for(let p=0;p<np;p++){ try{ c.setParameterValueByIndex(p,c.getParameterDefaultValue(p)); }catch(e){} }
        c.update();
        return JSON.stringify({nparam:np, ndraw:n, base0:base0, hitN:hits.length, hits:hits});
      }catch(e){ return 'ERR:'+e; }
    })()""", 180)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    print(f'  参数 {d.get("nparam")} 个 / drawable {d.get("ndraw")} 个')
    print(f'  基线 opacity（按 TARGETS 顺序）= {d.get("base0")}')
    hits = d.get('hits') or []
    print(f'\n  ⇒ 能改变这些图元的参数: **{len(hits)}** 个')
    for h in hits:
        print(f'\n    {h["param"]}  range={h["range"]} def={h["def"]}')
        for c_ in (h.get('changes') or []):
            print(f'       {c_}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
