#!/usr/bin/env python3
"""T2 根因验证：`TouchDrag17` 的热区是否被重叠判定区**抢走点击**。

## 假设（从 `gallery_src/index.html:6678-6687` 读出）
```js
if(cb){
  const areas=localHitAll(x,y);
  if(!areas.length) { costumeToggle(cb); return; }     // 没判定区 ⇒ 热区胜
  const aMin = min(areas 面积);
  const cArea = 热区面积;
  if(!hidden && cArea<=aMin) { costumeToggle(cb); return; }  // 热区更小 ⇒ 热区胜
  // 否则落到下面：判定区胜，costumeToggle **不被调用**
}
```
⇒ 若 `TouchDrag17` 的 `cArea > aMin`，点击会**播判定区的动作**，而**不脱鞋**。
⇒ 用户看到的就是「点了没反应（鞋没变）」—— 这正是 T2 的症状。

## 判据
读运行时的：
1. `costumeAreaOf(TouchDrag17)` 的有效面积
2. 该热区中心点处的 `localHitAll()` 里最小判定区面积
3. 比较两者 ⇒ 得出谁会胜出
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
PREF = os.path.join(ROOT, '.diag', 't2area')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--draw', default='TouchDrag17')
    ap.add_argument('--port', type=int, default=9976)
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
    time.sleep(3)

    print('=' * 90)
    print(f'T2 面积裁决验证（{a.model} / {a.draw}）')
    print('=' * 90)

    # 热区信息
    v = ev(f"""(()=>{{
      const out={{}};
      out.hasCostumeAreaOf = typeof window.__l2CostumeAreaOf;
      out.hasCostumeBoxes = typeof window.__l2CostumeBoxes;
      out.hasLocalHitAll = typeof window.__L2_LOCALHITALL;
      // 试几条出口名
      const names=['__l2CostumeAreaOf','__l2CostumeBoxes','__l2LocalHitAll','__L2_LOCALHITALL','__L2_HITLIVE'];
      for(const n of names) out[n]=typeof window[n];
      return JSON.stringify(out);
    }})()""", 20)
    print(f'\n【可用出口】{v}')

    # 用 __l2CostumeById 反推：先看该 draw 对应的装扮项
    v2 = ev(f"""(()=>{{
      try{{
        const cp=(window.__l2CostumeParams||{{}})['{a.model}'];
        if(!cp) return JSON.stringify({{no:'__l2CostumeParams'}});
        const it=cp.find(x=>x.draw==='{a.draw}');
        return JSON.stringify(it? {{id:it.id, lo:it.lo, hi:it.hi, def:it.def}}:{{no:'no item'}});
      }}catch(e){{ return JSON.stringify({{err:''+e}}); }}
    }})()""", 20)
    print(f'\n【装扮项】{v2}')

    # 关键：模拟点击该热区中心，看产品自己怎么裁决
    print(f'\n【面积裁决】走产品自己的 localHit / costume 逻辑')
    v3 = ev(f"""(()=>{{
      // 找该 draw 的热区几何中心（用 HITINFO 或 localHitAll 扫）
      const im=window.__l2ModelRef().internalModel;
      const core=im.coreModel;
      const di=core.getDrawableIndex('{a.draw}');
      if(di<0) return JSON.stringify({{no:'drawable {a.draw} 不存在'}});
      const p=core.getDrawableVertexPositions(di);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){{ sx+=p[k]; sy+=p[k+1]; n++; }}
      const cx=sx/n, cy=sy/n;
      // 该点有几类判定区命中？
      const hitAll = window.__L2_LOCALHITALL || window.__l2LocalHitAll || null;
      if(!hitAll) return JSON.stringify({{no:'localHitAll 出口未找到', cx, cy}});
      const areas = hitAll(cx, cy) || [];
      return JSON.stringify({{
        cx, cy,
        nAreas: areas.length,
        names: areas.map(o=>o.name).slice(0,8),
        areaVals: areas.map(o=>o.area).slice(0,8),
      }});
    }})()""", 30)
    print(f'  {str(v3)[:400]}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · 若该热区中心**有判定区命中** ⇒ 会走面积裁决
  · 若热区面积 > 最小判定区面积 ⇒ **判定区胜，costumeToggle 不被调用** ⇒ 用户点脱不了鞋
  · 若热区中心无判定区 ⇒ 热区直接胜，costumeToggle 会被调用

  ⇒ 前者正是 T2「点了没反应」的机制解释。''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
