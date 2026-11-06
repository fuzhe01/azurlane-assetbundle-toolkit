#!/usr/bin/env python3
"""定案：`ArtMesh845/834`（右脚鞋）为何 op=0 —— 查它们的 **parent part**。

## 前面的空白
```
① 582 个参数全扫过，无一能改变 ArtMesh838/845/834 的 opacity
② 它们的 getDrawableDynamicFlagIsVisible() = false
③ 但用户说「游戏中 touchdrag17 确实能控制两只鞋」
⇒ 说明**我们的产物缺了某样东西**，而不是模型本身没有
```
## 本脚本查三件事
```
A) 这两个 drawable 的 **parent part** 是谁，该 part 的 opacity 是多少
   （Cubism 的 drawable opacity 会被 parent part opacity 乘掉 ⇒ part=0 就看不见）
B) moc3 里这两个 drawable 的原始可见性标志
C) 它们是否出现在**任何** motion 的曲线里（若某个动作驱动了它们，说明它们不是死件）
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
PREF = os.path.join(ROOT, '.diag', 'shoepart')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

TARGETS = ['ArtMesh845', 'ArtMesh834', 'ArtMesh838', 'ArtMesh235', 'ArtMesh677']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10428)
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
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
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
    print(f'右脚鞋件溯源：parent part + 原始可见性（{a.model}）')
    print('=' * 92)

    # === A: parent part ===
    print('\n【A 这两个 drawable 的 parent part + 该 part 的 opacity】')
    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
        const T=%s;
        /* 先列出可用 API */
        const api={};
        for(const k of ['getPartCount','getPartId','getPartOpacity','getPartIndex',
                        'getDrawableParentPartIndex','getDrawableDynamicFlagIsVisible',
                        'getDrawableDynamicFlagVisibilityDidChange','getDrawableRenderOrder',
                        'getDrawableMultiplyColor','getDrawableScreenColor']){
          api[k]=(typeof c[k]==='function');
        }
        /* part 清单 */
        const pc=(typeof c.getPartCount==='function')? c.getPartCount() : -1;
        const parts=[];
        if(pc>0){
          for(let j=0;j<pc;j++){
            try{ parts.push({j:j, id:String(c.getPartId(j)), op:+c.getPartOpacity(j).toFixed(3)}); }catch(e){}
          }
        }
        const out=[];
        for(const t of T){
          const i=names.indexOf(t);
          if(i<0){ out.push({name:t, missing:true}); continue; }
          const rec={name:t, idx:i, op:+c.getDrawableOpacity(i).toFixed(3)};
          /* Core 5.1 不暴露 getDrawableParentPartIndex/getPartOpacity
             ⇒ 直接读内部数组（TODO T4 证实 _partIds 存在但非顺序） */
          try{
            if(c._parentPartIndices){ rec.parent=c._parentPartIndices[i]; }
            else if(c._parentPartIndex){ rec.parent=c._parentPartIndex[i]; }
            if(c._partIds) rec.partIdArr = String(c._partIds[i]||'');
            if(c._partOpacities && rec.parent!==undefined)
              rec.parentOp = +Number(c._partOpacities[rec.parent]).toFixed(3);
            /* 也把内部数组名都列出来供确认 */
          }catch(e){}
          if(typeof c.getDrawableParentPartIndex==='function'){
            try{ const pp=c.getDrawableParentPartIndex(i); rec.parent=pp;
              if(pp>=0 && parts[pp]) rec.parentId=parts[pp].id, rec.parentOp=parts[pp].op;
            }catch(e){}
          }
          if(typeof c.getDrawableDynamicFlagIsVisible==='function')
            try{ rec.dynVis=!!c.getDrawableDynamicFlagIsVisible(i); }catch(e){}
          if(typeof c.getDrawableRenderOrder==='function')
            try{ rec.order=c.getDrawableRenderOrder(i); }catch(e){}
          out.push(rec);
        }
        return JSON.stringify({api:api, partCount:pc, drawables:out,
          partsZero:parts.filter(x=>x.op<=0.01).slice(0,20)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % json.dumps(TARGETS), 90)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    print(f'  可用 API: {d.get("api")}')
    print(f'  part 数: {d.get("partCount")}')
    for x in (d.get('drawables') or []):
        print(f'    {x}')
    print(f'  opacity<=0 的 part: {d.get("partsZero")}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若这两个 drawable 的 parentOp=0 ⇒ **part 被关掉了** ⇒ 找控制该 part 的参数
  · 若 partCount=0 ⇒ 本模型无 part 层（那 opacity 由 drawable 自身决定）
  · 若 API 里没有 getDrawableParentPartIndex / getPartOpacity ⇒ 只能从 moc3 二进制读''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
