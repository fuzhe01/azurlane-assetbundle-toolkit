#!/usr/bin/env python3
"""找出「右脚鞋」到底归谁控制 —— 不靠假设，靠**穷举 582 个参数**的驱动图元。

## 我此前错在哪
```
① 只测了「有 diff 的参数」⇒ 只看 ShoseOff 的 11 个图元
② 只按「脚部 cy∈[-7,-3]」筛 ⇒ 漏掉了 cy 在腰部但视觉上属于脚的件
③ 认定 part 212 是资产层隐藏 ⇒ 但**没查过是不是别的参数（如 Param352/Param233）管它**
```
## 本脚本（穷举，不猜）
```
① 对 582 个参数，逐个做 min→max 差分
② 记录每个参数「能改变哪些 drawable 的 opacity 或顶点」
③ 反向索引：对**右脚候选图元**（cx>0.5 且 cy<-3，即真实的右脚区域），
   列出**所有**能改变它们的参数
④ 特别检查 Param352 / Param233 / Param494 / Param500 这类「构图参数」的驱动集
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
PREF = os.path.join(ROOT, '.diag', 'rightfoot')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

BATCH = 50


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_right_foot_full'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10490)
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

    def ev(expr, t=220):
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
    print(f'穷举 582 个参数的驱动集，找「右脚鞋」的真实控制者（{a.model}）')
    print('=' * 92)

    # ① 先建「右脚候选图元」清单：用当前状态下 **cx>0.5 且 cy<-3** 的所有 drawable
    #    （不论可见与否 —— 可能现在是隐藏的）
    print('\n【① 右脚区域候选图元（cx>0.5, cy<-3，不论可见）】')
    r0 = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const out=[];
        for(let i=0;i<n;i++){
          let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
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
          if(!bb) continue;
          if(bb.cx > 0.5 && bb.cy < -3 && bb.w < 12){
            out.push({i:i, name:nm, op:+c.getDrawableOpacity(i).toFixed(3), bb:bb});
          }
        }
        return JSON.stringify({n:out.length, list:out});
      }catch(e){ return 'ERR:'+e; }
    })()""", 90)
    d0 = {}
    try:
        d0 = json.loads(r0) if isinstance(r0, str) else {}
    except Exception:
        d0 = {}
    cand = d0.get('list') or []
    print(f'  候选 {len(cand)} 个：')
    for x in cand[:16]:
        bb = x['bb']
        print(f'    {x["name"]:<14} op={x["op"]} cx={bb["cx"]:>6} cy={bb["cy"]:>6} {bb["w"]}x{bb["h"]}')

    if not cand:
        print('  ✗ 没有右脚候选 ⇒ 坐标假设错了')
        ws.close()
        return 3

    cand_idx = [x['i'] for x in cand]
    cand_names = {x['i']: x['name'] for x in cand}

    # ② 分批扫参数，找「能改变候选图元」的
    print(f'\n【② 扫全部参数，找能改变这 {len(cand_idx)} 个候选的】')
    np_all = ev("(()=>{ try{ return window.__l2ModelRef().internalModel.coreModel"
                ".getParameterCount(); }catch(e){ return -1; } })()", 25)
    print(f'  参数总数: {np_all}')

    JS = """(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const IDX=%s;
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
        const snap=(v)=>{
          const o={op:[], cx:[]};
          for(const i of IDX){ try{ o.op.push(+c.getDrawableOpacity(i)); }catch(e){ o.op.push(null); }
                               try{ const vp=c.getDrawableVertexPositions(i);
                                 let s=0,k2=0;
                                 for(let k=0;k+1<vp.length;k+=2){ s+=vp[k]; k2++; }
                                 o.cx.push(k2? s/k2 : null); }catch(e){ o.cx.push(null); } }
          return o;
        };
        const np=c.getParameterCount();
        const from=%d, to=Math.min(%d, np);
        const hits=[];
        const base=snap();
        for(let p=from;p<to;p++){
          let pn=''; try{ pn=String(c.getParameterId(p)); }catch(e){ continue; }
          const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
          const def=c.getParameterDefaultValue(p);
          if(hi<=lo) continue;
          const chg=[];
          for(const v of [lo,hi]){
            c.setParameterValueByIndex(p,v); c.update();
            const cur=snap();
            for(let k=0;k<IDX.length;k++){
              const dOp=(cur.op[k]!==null && base.op[k]!==null)? Math.abs(cur.op[k]-base.op[k]) : 0;
              const dCx=(cur.cx[k]!==null && base.cx[k]!==null)? Math.abs(cur.cx[k]-base.cx[k]) : 0;
              if(dOp>0.05 || dCx>0.5){
                chg.push({i:IDX[k], nm:names[IDX[k]], dOp:+dOp.toFixed(3), dCx:+dCx.toFixed(2)});
              }
            }
          }
          c.setParameterValueByIndex(p,def); c.update();
          if(chg.length) hits.push({param:pn, range:[+lo.toFixed(2),+hi.toFixed(2)], chg:chg.slice(0,6)});
        }
        return JSON.stringify({from:from,to:to,hits:hits});
      }catch(e){ return 'ERR:'+e; }
    })()""" % (json.dumps(cand_idx), 0, 0)

    allhits = {}
    for s in range(0, int(np_all), BATCH):
        e_ = min(s + BATCH, int(np_all))
        js = JS.replace('const from=0, to=Math.min(0, np);',
                        'const from=%d, to=Math.min(%d, np);' % (s, e_))
        r = ev(js, 220)
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        if not d or d.get('hits') is None:
            print(f'  批 [{s},{e_}) 失败: {str(r)[:100]}')
            continue
        for h in d['hits']:
            allhits.setdefault(h['param'], h)
        print(f'  批 [{s},{e_}) 完成，累计命中 {len(allhits)}')

    print(f'\n【③ 能改变右脚区域图元的参数共 **{len(allhits)}** 个】')
    for pn, h in sorted(allhits.items()):
        print(f'\n  {pn}  range={h["range"]}')
        for c_ in (h.get('chg') or []):
            print(f'     {c_}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若命中里**没有** ShoseOff ⇒ 说明我上一轮扫的是「脚部可见件」而非「右脚全部件」，
    漏掉了真正的右脚鞋 ⇒ 那就是我取证错了
  · 若命中里有 ShoseOff 但只改 dOp 不改 dCx ⇒ 右脚鞋只受顶点位移控制（形态切换）
  · 若有别的参数（Param352/233/494/500）能改右脚 ⇒ 那才是正确控制者 ⇒ 我该接线它
  · 若**一个参数都不能改** ⇒ 才算真的落在资产层''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
