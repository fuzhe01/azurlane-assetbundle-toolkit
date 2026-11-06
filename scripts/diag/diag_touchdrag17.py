#!/usr/bin/env python3
"""查 `ougen_8` 的 `TouchDrag17` 到底控制什么（用户说它能控制两只鞋）。

## 用户原话
> 「游戏中判定区 touchdrag17 确实能控制两只鞋」

## 已确证（必须放在这里，避免重复劳动）
```
① moc3 是从 AssetBundle **直接提取的原始字节**（reconstruct_live2d.py:265-268
   `moc3_data = extract_moc3(env); f.write(moc3_data)`，无重建/无裁剪）
   ⇒ 模型文件就是游戏原版
② part 212（含 ArtMesh838/845/834/846/806/813… 共 38 个）在**任何 582 参数下都不显示**
   ⇒ 那一批是美术固定隐藏的备用件，不是用户说的"第二只鞋"
③ ShoseOff 控制 11 个图元：左侧 255/256/257/676/258/315（显隐）+ 右侧 843/833/848（顶点位移）
```

## 本脚本查 TouchDrag17 这条记录的全部字段
```
· action_trigger（type / target / circle / action）
· parameter（它写哪个参数）
· react / listener_data / state_sets
· 它驱动的参数在 V 空间控制哪些 drawable（左右分布）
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
PREF = os.path.join(ROOT, '.diag', 'td17')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10432)
    a = ap.parse_args()

    print('=' * 92)
    print('`ougen_8` 的 `TouchDrag17` 控制什么')
    print('=' * 92)

    # 先看产物里这条记录
    mp = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    d = json.load(open(mp, encoding='utf-8'))
    rows = [r for r in (d.get(a.model) or []) if isinstance(r, dict)]
    print(f'\n【① 产物里 TouchDrag17 相关行】')
    for r in rows:
        if str(r.get('draw') or '') == 'TouchDrag17':
            print(f'  {json.dumps(r, ensure_ascii=False)[:400]}')

    # 再看源表
    src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
    print(f'\n【② 源表（ship_l2d.json）里 draw_able_name=TouchDrag17 的行】')
    n = 0
    for k, r in src.items():
        if not isinstance(r, dict):
            continue
        if str(r.get('draw_able_name') or '') == 'TouchDrag17':
            n += 1
            print(f'  id={k}')
            for f in ('parameter', 'offset_x', 'offset_y', 'start_value', 'range',
                      'action_trigger', 'action_trigger_active', 'listener_data',
                      'react_condition', 'mode', 'revert', 'smooth'):
                v = r.get(f)
                if v not in (None, '', [], {}):
                    print(f'    {f} = {json.dumps(v, ensure_ascii=False)[:200]}')
    print(f'  共 {n} 条')

    # 若有 parameter，查它驱动哪些 drawable（左右分布）
    params = sorted({str(r.get('parameter')) for r in src.values()
                     if isinstance(r, dict) and str(r.get('draw_able_name') or '') == 'TouchDrag17'
                     and r.get('parameter') not in (None, '', 'empty')})
    print(f'\n【③ TouchDrag17 写哪些参数】{params}')

    if not params:
        print('  ⚠️ 它没有 parameter 字段 ⇒ 可能是纯动作触发（type=2/3）')
        print('  ⇒ 那只鞋的控制可能来自它播的动作，而不是参数')

    # 用页面探针查这些参数在 V 空间控制的范围
    if params:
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
        if ws:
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

            print('\n【④ 这些参数在 V 空间驱动哪些 drawable（opacity + 顶点位移）】')
            for pn in params:
                r = ev("""(()=>{
                  try{
                    const c=window.__l2ModelRef().internalModel.coreModel;
                    const p=c.getParameterIndex(%s);
                    if(p<0) return JSON.stringify({exists:false});
                    const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
                    const n=c.getDrawableCount();
                    const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
                    const snap=(v)=>{ c.setParameterValueByIndex(p,v); c.update();
                      const out=[]; for(let i=0;i<n;i++){
                        try{ const vp=c.getDrawableVertexPositions(i);
                          let bb=null;
                          if(vp&&vp.length){ let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
                            for(let k=0;k+1<vp.length;k+=2){ const x=vp[k],y=vp[k+1];
                              if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
                            bb={cx:+((x0+x1)/2).toFixed(2), cy:+((y0+y1)/2).toFixed(2)}; }
                          out.push({op:+c.getDrawableOpacity(i).toFixed(3), bb:bb});
                        }catch(e){ out.push(null); }
                      } return out; };
                    const A=snap(lo), B=snap(hi);
                    const ch=[];
                    for(let i=0;i<n;i++){
                      const x=A[i], y=B[i];
                      if(!x||!y||!x.bb||!y.bb) continue;
                      const dop=Math.abs(x.op-y.op);
                      const dx=Math.abs(x.bb.cx-y.bb.cx), dy=Math.abs(x.bb.cy-y.bb.cy);
                      if(dop>0.01||dx>0.05||dy>0.05)
                        ch.push({name:names[i], cy:x.bb.cy,
                          dop:+dop.toFixed(3), dx:+dx.toFixed(2), dy:+dy.toFixed(2)});
                    }
                    c.setParameterValueByIndex(p, c.getParameterDefaultValue(p)); c.update();
                    const L=ch.filter(x=>x.cy>=0.5||x.cy<-1).length;
                    return JSON.stringify({exists:true, lo:+lo.toFixed(2), hi:+hi.toFixed(2),
                      chN:ch.length, ch:ch});
                  }catch(e){ return 'ERR:'+e; }
                })()""" % json.dumps(pn), 120)
                dd = {}
                try:
                    dd = json.loads(r) if isinstance(r, str) else {}
                except Exception:
                    dd = {}
                print(f'\n  {pn}: range=[{dd.get("lo")},{dd.get("hi")}] 影响 **{dd.get("chN")}** 个')
                for x in (dd.get('ch') or [])[:12]:
                    side = 'R' if x['cy'] is None else ('脚区' if -7 <= x['cy'] <= -3 else '')
                    print(f'    {x["name"]:<14} cy={x["cy"]:<7} dop={x["dop"]} dx={x["dx"]} dy={x["dy"]} {side}')

            ws.close()
            subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return 0


if __name__ == '__main__':
    sys.exit(main())
