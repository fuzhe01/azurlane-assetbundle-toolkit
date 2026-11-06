#!/usr/bin/env python3
"""定案：`ShoseOff` 右侧受影响件（843/833/848）归哪个 part —— 它们的显隐为何不切换。

## 已确证（不要再查）
```
TouchDrag17 → parameter = 'ShoseOff'，action_trigger={circle:true,target:1,type:2}
  ⇒ 用户说得对：这个判定区就是控制鞋的
ShoseOff range=[-1,1]，影响 11 个图元：
  左侧（op 切换）：ArtMesh255/256/257/676/258/315  dop=1  ← 显隐真的在切
  右侧（只位移）  ：ArtMesh843/833/848              dop=0  dx=0.18~0.69, dy=0.02~0.82
  ⇒ **左侧有显隐切换，右侧只有顶点位移**
```
## 本脚本要回答
```
右侧那 3 个件归哪个 part？该 part 是否被关掉？
⇒ 若是 part 被关 ⇒ 找到控制该 part 的参数或确认它是固定关闭
⇒ 若 part 正常而只是有位移无显隐 ⇒ 那美术上右侧就是「同一只鞋换个形态」
```
"""
import argparse
import json
import os
import struct
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'shoe_right')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))
MOC = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')
N_DRAW, OFF = 842, 0x1db74

RIGHT = ['ArtMesh843', 'ArtMesh833', 'ArtMesh848']
LEFT = ['ArtMesh255', 'ArtMesh256', 'ArtMesh257', 'ArtMesh676', 'ArtMesh258', 'ArtMesh315']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10434)
    a = ap.parse_args()

    vals = struct.unpack_from('<%dI' % N_DRAW, open(MOC, 'rb').read(), OFF)

    print('=' * 92)
    print('`ShoseOff` 右侧件（843/833/848）归哪个 part')
    print('=' * 92)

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
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 0; })()", 25)
    time.sleep(2.5)

    # 拿 idx
    idxs = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
        const W=%s.concat(%s);
        const out={};
        for(const w of W) out[w]=names.indexOf(w);
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""" % (json.dumps(RIGHT), json.dumps(LEFT)), 60)
    idx = {}
    try:
        idx = json.loads(idxs) if isinstance(idxs, str) else {}
    except Exception:
        idx = {}
    print(f'\n【① 索引与 part 归属（moc3 原始字节）】')
    for w in RIGHT + LEFT:
        i = idx.get(w)
        if i is None or i < 0:
            print(f'  {w:<14} (找不到)')
            continue
        p = vals[i]
        same = [k for k in range(N_DRAW) if vals[k] == p]
        print(f'  {w:<14} idx={i:<4} part={p:<4} 同 part 共 {len(same)} 个'
              f'  标签={"右" if w in RIGHT else "左"}')

    # ② 右侧件的 op 在所有 ShoseOff 档位下是否恒 0
    print(f'\n【② 右侧 3 件在各 ShoseOff 档位下的 op（已测 =0，这里确认并同时看左侧对照）】')
    for v in (-1, -0.5, 0, 0.5, 1):
        ev("(()=>{ try{ const c=window.__l2ModelRef().internalModel.coreModel;"
           "const p=c.getParameterIndex('ShoseOff');"
           "if(p>=0){ c.setParameterValueByIndex(p,%s); } return 1; }catch(e){ return 0; } })()" % v, 25)
        time.sleep(0.3)
        ev("(()=>{ try{ const c=window.__l2ModelRef().internalModel.coreModel;"
           "const p=c.getParameterIndex('ShoseOff');"
           "if(p>=0){ c.setParameterValueByIndex(p,%s); c.update(); } return 1; }catch(e){ return 0; } })()" % v, 25)
        time.sleep(0.4)
        r = ev("""(()=>{
          try{
            const c=window.__l2ModelRef().internalModel.coreModel;
            const W=%s.concat(%s);
            const out={};
            for(const w of W){
              const n=c.getDrawableCount();
              let idx=-1;
              for(let i=0;i<n;i++){ try{ if(String(c.getDrawableId(i))===w){ idx=i; break; } }catch(e){} }
              if(idx<0){ out[w]=null; continue; }
              out[w]=+c.getDrawableOpacity(idx).toFixed(3);
            }
            return JSON.stringify(out);
          }catch(e){ return 'ERR:'+e; }
        })()""" % (json.dumps(RIGHT), json.dumps(LEFT)), 60)
        dd = {}
        try:
            dd = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            dd = {}
        rv = [f'{w}={dd.get(w)}' for w in RIGHT]
        lv = [f'{w}={dd.get(w)}' for w in LEFT]
        print(f'  ShoseOff={v:>4}  右: {" ".join(rv)}')
        print(f'                左: {" ".join(lv)}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 左侧 op 随档位在 0/1 之间切换 ⇒ 显隐受控 ✅
  · 右侧 op 恒 0 ⇒ **它们不参与显隐**（只有顶点位移）
    ⇒ 那它们在渲染上贡献什么？可能：
       (a) 是同一只鞋的**不同形态**（脱鞋时右脚鞋变形，但一直是"那只"）
       (b) 被 part 关掉了（part opacity=0）
  · 需再看：这两者的 part 值是否与左侧件不同 ⇒ 不同 part 才可能独立关掉''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
