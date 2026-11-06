#!/usr/bin/env python3
"""定案：part 212（右脚鞋所属部件，38 个 drawable）为什么全隐藏。

## 已确证
```
parentPartIndices（moc3 原始字节，offset 0x1db74 起的 842 个 uint32）：
  ArtMesh235  (左脚鞋, 可见)   → part 64   同组 11 个
  ArtMesh838/845/834 (右脚鞋)  → part 212  同组 38 个   ← 三块同属一个部件
⇒ 不是「没有归属部件」，是**该部件被关掉了**
```
## 本脚本查
```
① part 212 的 38 个 drawable 是哪些、各自的 opacity
② 哪个**参数**能让它们 op 从 0→1（扫 582 参数，只测这 38 个，比全扫快得多）
③ 那 38 个里有几个是"脚部"（cy∈[-7,-3]）⇒ 确认这就是鞋
④ 用户说「touchdrag17 能控制两只鞋」⇒ 查 TouchDrag17 这条记录的
   action_trigger / react / parameter，看它指向哪个参数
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
PREF = os.path.join(ROOT, '.diag', 'part212')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))
MOC = os.path.join(ROOT, 'Output', 'Live2D', 'ougen_8', 'ougen_8.moc3')
N_DRAW, N_PART, OFF = 842, 310, 0x1db74


def part_members():
    b = open(MOC, 'rb').read()
    vals = struct.unpack_from('<%dI' % N_DRAW, b, OFF)
    return [i for i in range(N_DRAW) if vals[i] == 212], vals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10430)
    a = ap.parse_args()

    members, vals = part_members()
    print('=' * 92)
    print('part 212（右脚鞋部件）定案')
    print('=' * 92)
    print(f'  part 212 的 drawable 索引: {len(members)} 个')
    print(f'  {members}')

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

    # ① 这 38 个是谁、op 多少、在哪
    print('\n【① part 212 的 38 个 drawable】')
    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const IDX=%s;
        const out=[];
        for(const i of IDX){
          let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
          const op=+c.getDrawableOpacity(i).toFixed(3);
          let bb=null;
          try{
            const vp=c.getDrawableVertexPositions(i);
            if(vp&&vp.length){
              let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
              for(let k=0;k+1<vp.length;k+=2){
                const x=vp[k], y=vp[k+1];
                if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;
              }
              bb={cx:+((x0+x1)/2).toFixed(2), cy:+((y0+y1)/2).toFixed(2),
                  w:+(x1-x0).toFixed(2), h:+(y1-y0).toFixed(2)};
            }
          }catch(e){}
          out.push({i:i, name:nm, op:op, bb:bb,
            dynVis:(typeof c.getDrawableDynamicFlagIsVisible==='function')
              ? !!c.getDrawableDynamicFlagIsVisible(i) : null});
        }
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""" % json.dumps(members), 90)
    arr = []
    try:
        arr = json.loads(r) if isinstance(r, str) else []
    except Exception:
        arr = []
    vis = [x for x in arr if x.get('op', 0) > 0.01]
    print(f'  其中 op>0 的: **{len(vis)}** 个')
    foot = [x for x in arr if x.get('bb') and -7 <= x['bb']['cy'] <= -3]
    print(f'  其中落在脚部（cy∈[-7,-3]）的: **{len(foot)}** 个')
    for x in foot[:12]:
        bb = x['bb']
        print(f'    {x["name"]:<14} op={x["op"]} cx={bb["cx"]} cy={bb["cy"]} {bb["w"]}x{bb["h"]} dynVis={x["dynVis"]}')

    # ② 扫参数，只测这 38 个（快）
    print('\n【② 扫 582 个参数，找能让 part 212 任一 drawable op 变的】')
    r2 = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const IDX=%s;
        const base=IDX.map(i=>+c.getDrawableOpacity(i));
        const np=c.getParameterCount();
        const hits=[];
        for(let p=0;p<np;p++){
          let pn=''; try{ pn=String(c.getParameterId(p)); }catch(e){ continue; }
          const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
          const def=c.getParameterDefaultValue(p);
          if(hi<=lo) continue;
          let chg=false, detail=[];
          for(const v of [lo,hi]){
            c.setParameterValueByIndex(p,v); c.update();
            for(let k=0;k<IDX.length;k++){
              const o=+c.getDrawableOpacity(IDX[k]);
              if(Math.abs(o-base[k])>0.05){ chg=true; detail.push({i:IDX[k], at:+v.toFixed(2), op:+o.toFixed(3)}); break; }
            }
            if(chg) break;
          }
          c.setParameterValueByIndex(p,def); c.update();
          if(chg) hits.push({param:pn, range:[+lo.toFixed(2),+hi.toFixed(2)], detail:detail});
        }
        return JSON.stringify({np:np, hitN:hits.length, hits:hits});
      }catch(e){ return 'ERR:'+e; }
    })()""" % json.dumps(members), 200)
    d2 = {}
    try:
        d2 = json.loads(r2) if isinstance(r2, str) else {}
    except Exception:
        d2 = {}
    print(f'  参数 {d2.get("np")} 个 ⇒ 能改变 part 212 的: **{d2.get("hitN")}** 个')
    for h in (d2.get('hits') or []):
        print(f'    {h["param"]}  range={h["range"]}  {h["detail"]}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 hitN = 0 ⇒ part 212 在任何参数下都不显示 ⇒ **模型里这一部件永久关闭**
    · 若 hitN > 0 ⇒ 找到开关了，只需接线
  · 用户在游戏里看到的两只鞋，若我们这个模型只有一只 ⇒ 需对比源包 moc3
    （本项目 Output 里的是重建产物；源包原始 moc3 在 AssetBundle 内）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
