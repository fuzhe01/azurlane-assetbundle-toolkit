#!/usr/bin/env python3
"""T2 收尾：`ShoseOff` 与 `Stock1` 热区是否**空间重叠**（点鞋却切丝袜）。

## 现状
```
ShoseOff 盒（修正后）: x∈[-1.50, 0.22]  y∈[2.18, 5.04]
在盒中心点 __costumeHit 返回 **Stock1**（非 ShoseOff）
```

## 要查
1. `Stock1` 的盒是否覆盖 `ShoseOff` 的中心
2. 两者渲染序 `zOrd` 谁大
3. 重叠面积占 `ShoseOff` 的比例

## 判据
若 `Stock1` 盒**完全包住** `ShoseOff` 的可见件 ⇒ 用户点鞋必然点到丝袜
⇒ 这才是 T2「点不动鞋」的**最后一层**原因（与映射缺失无关，是热区叠在一起）。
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 't2over')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_overlap_analysis'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10024)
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
                        '--window-size=1200,800',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 90)
    print(f'热区重叠分析（{a.model}）')
    print('=' * 90)

    v = ev("""(()=>{
      const bs=window.__costumeBoxes?window.__costumeBoxes():[];
      const sel=bs.filter(o=>['ShoseOff','Stock1','Stock2','Param352','Param233'].includes(o.id));
      const out=bs.map(o=>({id:o.id, box:o.box, zOrd:o.zOrd, n:o.n, nVis:o.nVis,
                            area:o.area}));
      return JSON.stringify({targets:sel.map(o=>({id:o.id, box:o.box, zOrd:o.zOrd,
                                                  n:o.n, nVis:o.nVis, area:o.area})),
                             allN:bs.length});
    })()""", 40)
    print(f'\n【目标热区】\n  {str(v)[:800]}')

    # 关键：ShoseOff 的可见件是否被 Stock1 覆盖
    print(f'\n【可见件的渲染序对比】')
    v2 = ev("""(()=>{
      const bs=window.__costumeBoxes?window.__costumeBoxes():[];
      const a=bs.find(o=>o.id==='ShoseOff');
      const b=bs.find(o=>o.id==='Stock1');
      if(!a||!b) return JSON.stringify({no:'缺'});
      // 各自可见件的 zOrd 范围
      const va=(a.parts||[]).filter(p=>p.vis&&p.op>0.02);
      const vb=(b.parts||[]).filter(p=>p.vis&&p.op>0.02);
      const ov=(x,y)=>!(x.x1<y.x0||y.x1<x.x0||x.y1<y.y0||y.y1<x.y0);
      const sh=x=>x?{x0:+x.x0.toFixed(2),y0:+x.y0.toFixed(2),x1:+x.x1.toFixed(2),y1:+x.y1.toFixed(2)}:null;
      return JSON.stringify({
        shose_bits: va.map(p=>({i:p.i, ro:p.ro, op:+p.op.toFixed(2), pb:sh(p.pb)})),
        stock1_bits: vb.map(p=>({i:p.i, ro:p.ro, op:+p.op.toFixed(2), pb:sh(p.pb)}).constructor===Object?null:null),
        stock1_count: vb.length,
        overlap: ov(a.box, b.box),
        shose_box: sh(a.box), stock1_box: sh(b.box),
        shose_z: a.zOrd, stock1_z: b.zOrd,
      });
    })()""", 40)
    print(f'  {str(v2)[:700]}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · 若 `shose_box` ⊂ `stock1_box` ⇒ 丝袜热区把鞋包住了 ⇒ 点鞋必点丝袜
  · 若 `stock1_z` > `shose_z` ⇒ 即使两者都命中，也判给 Stock1（渲染序大者胜）
  · 两者同时成立 ⇒ **T2 的最后一层原因：热区空间重叠 + 渲染序劣势**''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
