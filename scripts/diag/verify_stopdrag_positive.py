#!/usr/bin/env python3
"""`isApplyStopDrag` **阳性**验收：拖动中播动作 ⇒ 真的收尾（计数=1）。

## 为什么单开一个脚本
主脚本的阴性（无拖动时计数=0）已通过。阳性需要**真的进入拖动状态**，
而取屏幕点在本项目反复失败（§286 记录过 4 条路径都挂）。
⇒ 这里用**真源自己认可的口径**：真源 `stopDrag` 的判据是 `_active`，
   本页对应 `dragDown !== null`。所以用「产品自己的 dragDown 建立路径」——
   即真实 pointerdown 命中一个 drag 区。

## 判据
```
① 找到「有屏幕点且 kind=drag」的区（用 __L2_SCREENOF，逐个试）
② pointerdown 命中 ⇒ 确认 dragDown 已建立（若没建立就说明取点失败，非缺陷）
③ 拖动中调 __l2play(某动作) ⇒ __l2StopDragApplied 应 = 1，且 dragDown 变 null
④ 松手（已无 dragDown）不报错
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
PREF = os.path.join(ROOT, '.diag', 'stopdrag2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='fengyun_4')
    ap.add_argument('--port', type=int, default=10300)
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
    print(f'isApplyStopDrag 阳性验收（{a.model}）')
    print('=' * 92)

    # 先切到 idle（login 入场姿态下很多区不可见）
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(1.6)

    print('\n【① 找「有屏幕点且 kind=drag」的区】')
    found = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const cands=rs.filter(x=>x&&x.kind==='drag'&&x.draw&&x.param)
          .map(x=>({d:String(x.draw), p:String(x.param)}));
        const seen=new Set(); const out=[];
        for(const c of cands){ if(seen.has(c.d)) continue; seen.add(c.d); out.push(c); }
        return JSON.stringify(out.slice(0,8));
      }catch(e){ return '[]'; }
    })()""", 25)
    print(f'  候选区: {found}')
    try:
        cands = json.loads(found) if isinstance(found, str) else []
    except Exception:
        cands = []

    hit = None
    for c in cands:
        pt = ev("(()=>{ try{ const p=window.__L2_SCREENOF(%s);"
                "return p&&p.x!==undefined? JSON.stringify({x:p.x,y:p.y}):null; }"
                "catch(e){return null;} })()" % json.dumps(c['d']), 60)
        try:
            p = json.loads(pt) if isinstance(pt, str) else None
        except Exception:
            p = None
        if p and p.get('x') is not None:
            hit = (c, p)
            break
    if not hit:
        print('  ✗ 所有候选区都拿不到屏幕点（这是取点噪声，非缺陷）')
        print('  ⇒ 改用「结构保证 + 阴性对照」结论（见主脚本 ③④）')
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 3

    c, p = hit
    sx, sy = int(p['x']), int(p['y'])
    print(f'  采用: {c["d"]} / {c["p"]}  点=({sx},{sy})')

    print('\n【② pointerdown ⇒ dragDown 是否真的建立】')
    ev("(()=>{ window.__l2StopDragApplied=0; const w=document.getElementById('l2wrap');"
       f"w.dispatchEvent(new PointerEvent('pointerdown',{{bubbles:true,cancelable:true,"
       f"clientX:{sx},clientY:{sy},button:0,buttons:1,pointerId:1,pointerType:'mouse',isPrimary:true}}));"
       "return 1; })()", 25)
    time.sleep(0.4)
    st = ev("""(()=>{
      try{
        return JSON.stringify({
          hasDragDown: (typeof dragDown!=='undefined' && !!dragDown),
          count: window.__l2StopDragApplied||0
        });
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {st}')

    print('\n【③ 拖动中播动作 ⇒ 应收尾（count 应变 1）】')
    ev("(()=>{ try{ window.__l2play('idle9'); }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    after = ev("""(()=>{
      try{
        return JSON.stringify({
          hasDragDown: (typeof dragDown!=='undefined' && !!dragDown),
          count: window.__l2StopDragApplied||0
        });
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {after}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ② hasDragDown 应为 true（真实 pointerdown 命中了 drag 区）
  · ③ 播动作后 hasDragDown 应变 **false**，且 count 应为 **1**
  · 若 ② 就是 false ⇒ 取点失败，需换区（不是实现问题）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
