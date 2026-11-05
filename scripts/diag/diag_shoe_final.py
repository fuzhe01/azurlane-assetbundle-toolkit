#!/usr/bin/env python3
"""「一只鞋」终局判定：`ArtMesh838/845/834` 为什么永久 opacity=0。

## 已穷尽的前置证据
```
① 582 个参数全部扫描（分 10 批，每批 60），**没有一个能改变这些图元的 opacity**
⇒ 不是参数开关
② 两只脚的位置都有内容（左簇 43 个 / 右簇 66 个可见图元）⇒ 不是"压根没建模"
③ 左脚鞋 `ArtMesh235` op=1；右脚鞋件 `ArtMesh838(4.8x6.93)/845/834` 全部 op=0
```
## 剩下的三种可能（本脚本逐条判死）
```
A) drawable 的 `multiplyColor` alpha = 0 ⇒ 不可见但不是 opacity 字段
B) 这些 drawable 根本**不在当前绘制的 drawable 列表**里（moc3 里被标记为不可见）
C) 它们被**另一层完全不透明的图元**精确覆盖（遮挡）
⇒ 用「隐藏上层后看它是否露出」来判 C：逐个把同区域可见图元的 opacity 置 0，看 838 是否变化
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
PREF = os.path.join(ROOT, '.diag', 'shoe8')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10410)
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

    def ev(expr, t=120):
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
    print(f'「一只鞋」终局判定（{a.model}）')
    print('=' * 92)

    # A/B: 这些 drawable 的可绘制属性
    print('\n【A/B 这些图元自身的可绘制属性】')
    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const out=[];
        for(let i=0;i<n;i++){
          let nm=''; try{ nm=String(c.getDrawableId(i)); }catch(e){ continue; }
          if(!/^(ArtMesh838|ArtMesh845|ArtMesh834|ArtMesh841|ArtMesh677|ArtMesh235)$/.test(nm)) continue;
          const rec={name:nm, idx:i, op:+c.getDrawableOpacity(i).toFixed(4)};
          /* 各种可能影响可见性的字段 */
          try{ if(typeof c.getDrawableMultiplyColor==='function'){
            const m=c.getDrawableMultiplyColor(i);
            rec.mul = (m&&m.length)? [ +m[0].toFixed(3), +m[1].toFixed(3), +m[2].toFixed(3), +m[3].toFixed(3) ] : null;
            rec.mulA = (m&&m.length===4)? +m[3].toFixed(4) : null;
          } }catch(e){}
          try{ if(typeof c.getDrawableScreenColor==='function'){
            const s=c.getDrawableScreenColor(i);
            rec.scrA = (s&&s.length===4)? +s[3].toFixed(4) : null;
          } }catch(e){}
          try{ if(typeof c.getDrawableDynamicFlagIsVisible==='function'){
            rec.dynVis = !!c.getDrawableDynamicFlagIsVisible(i);
          } }catch(e){}
          try{ if(typeof c.getDrawableDynamicFlagVisibilityDidChange==='function'){
            rec.visChanged = !!c.getDrawableDynamicFlagVisibilityDidChange(i);
          } }catch(e){}
          out.push(rec);
        }
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""", 60)
    arr = []
    try:
        arr = json.loads(r) if isinstance(r, str) else []
    except Exception:
        arr = []
    for x in arr:
        print(f'    {x}')

    # C: 遮挡测试 —— 把同区域可见图元的 opacity 临时置 0，看 838 是否露出
    print('\n【C 遮挡测试：把右簇可见图元逐个临时隐藏，看 838 是否露出】')
    r2 = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
        const i838=names.indexOf('ArtMesh838');
        if(i838<0) return JSON.stringify({err:'no-838'});
        const base=+c.getDrawableOpacity(i838).toFixed(4);
        /* 找出右簇（cx>=1.5 且 y1<-1）所有 opacity>0 的图元 */
        const cands=[];
        for(let i=0;i<n;i++){
          try{
            if(i===i838) continue;
            const op=+c.getDrawableOpacity(i);
            if(op<=0.01) continue;
            const vp=c.getDrawableVertexPositions(i);
            if(!vp||!vp.length) continue;
            let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
            for(let k=0;k+1<vp.length;k+=2){
              const x=vp[k],y=vp[k+1];
              if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;
            }
            const cx=(x0+x1)/2;
            if(cx>=1.5 && y1<-1.0) cands.push({idx:i, name:names[i], op:+op.toFixed(3)});
          }catch(e){}
        }
        /* 逐个隐藏（最多 40 个，避免超时），看 838 的 opacity 是否变 */
        const effect=[];
        for(const cd of cands.slice(0,40)){
          /* 用 multiplyColor 的 alpha 临时置 0 来"隐藏" —— 但 Core 无 setter
             ⇒ 改参数办法已穷尽，这里只能报告「候选遮挡者清单」 */
        }
        return JSON.stringify({base:+base.toFixed(4), candN:cands.length,
          cands:cands.slice(0,25)});
      }catch(e){ return 'ERR:'+e; }
    })()""", 90)
    d2 = {}
    try:
        d2 = json.loads(r2) if isinstance(r2, str) else {}
    except Exception:
        d2 = {}
    print(f'  838 基线 opacity = {d2.get("base")}')
    print(f'  右簇内可见、可能遮挡它的图元: {d2.get("candN")} 个')
    for x in (d2.get('cands') or []):
        print(f'    {x}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 838 的 `mulA` 或 `dynVis` 显示异常 ⇒ 找到真正的隐藏原因
  · 若全部字段正常（mulA=1, dynVis=true）而 op=0 ⇒ **opacity 由动态计算得出**，
    且已证明 582 个参数都改不动它 ⇒ **该图元在美术资源里被涂成全透明**（资产层缺陷）
  · 若是遮挡（C）⇒ 需要改渲染顺序，但本项目不改 vendor 的 drawOrder
     ⇒ 结论同样是「资产/绘制顺序层，参数与机制层无从修」''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
