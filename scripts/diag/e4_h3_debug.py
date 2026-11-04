#!/usr/bin/env python3
"""诊断 E4 的 H3 假阴性：为什么 ougen_8 报 0 个可用判定区（实际有 11 个）。

## 现象
```
ougen_8      : H2=55  H3=0/44   参数=582  → PARTIAL（H3/H4 失败）
ailunsamuna_3: H2=33  H3=4/5    参数=190  → PASS
```
`ougen_8` 的 H3=0 是**假阴性** —— C4 验收时实测它有 11 个可用区。

## 三个候选原因
1. **读得太早**：`__L2_HITUSE` 依赖 `geomOf`，而 `geomOf` 要读顶点位置；
   顶点在首帧渲染前可能是空的 ⇒ 全被挡掉 ⇒ 返回 0
2. **`__L2_HITUSE` 未定义**：探针出口只在某些路径注册
3. **注册数 vs 可用数的关系**：`nReg` 取的是 `settings.hitAreas`（model3 里的），
   而实际补全后 hitAreas 更多 —— 需要核对口径

## 判据
分别读：
· `typeof window.__L2_HITUSE`
· 直接调用它得到什么
· `hitAreas` 实际长度（页面内部变量）
· 顶点是否非空（`getDrawableVertexPositions` 首个非空索引）
· 多久之后才稳定（轮询 N 次看 H3 何时 > 0）

用法:
  py -3 scripts/diag/e4_h3_debug.py --model ougen_8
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PREF = os.path.join(ROOT, '.diag', 'e4dbg')
BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'

PROBE_JS = r"""(()=>{
  const L = (typeof l2State!=='undefined') ? l2State : null;
  const im = (L&&L.app&&L.app.stage&&L.app.stage.children[0])
             ? L.app.stage.children[0].internalModel : null;
  if(!im) return JSON.stringify({ready:false});
  const core = im.coreModel;
  const out = {
    ready: true,
    hasHitUse: (typeof window.__L2_HITUSE === 'function'),
    hitUse: null,
    hitErr: null,
    nSettingsHitAreas: (im.settings && im.settings.hitAreas) ? im.settings.hitAreas.length : -1,
    nDrawables: core._model ? core._model.drawables.count : -1,
    // 顶点是否非空：数有多少 drawable 的顶点数组非空
    nWithVerts: 0,
    firstVert: null,
    ppu: im.pixelsPerUnit || 1,
    cux: im.width / (im.pixelsPerUnit || 1),
    cuy: im.height / (im.pixelsPerUnit || 1),
  };
  if (out.hasHitUse) {
    try { out.hitUse = window.__L2_HITUSE(); }
    catch(e) { out.hitErr = '' + e; }
  }
  try {
    const ids = core._model ? core._model.drawables.ids : [];
    for (let i=0;i<ids.length;i++){
      const id = String(ids[i]);
      if (!/^Touch/i.test(id)) continue;
      const p = core.getDrawableVertexPositions(i);
      if (p && p.length) {
        out.nWithVerts++;
        if (!out.firstVert) out.firstVert = {id, len:p.length, head:[p[0],p[1],p[2],p[3]]};
      }
    }
  } catch(e){}
  return JSON.stringify(out);
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9750)
    ap.add_argument('--polls', type=int, default=8)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    prof = os.path.join(PREF, a.model)
    os.makedirs(prof, exist_ok=True)

    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          f"Where-Object {{ $_.CommandLine -like '*{PREF.replace(chr(92), chr(92)*2)}*' }} | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'{BASE_URL}?ship={a.model}&_t={int(time.time()*1000)}'
    chrome_tree.launch([
        P.CHROME, f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
        f'--user-data-dir={prof}', '--no-first-run', '--no-default-browser-check',
        '--headless=new', '--window-size=1400,950', url,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws_url = None
    t0 = time.time()
    while time.time() - t0 < 40:
        try:
            for t in json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json', timeout=2)):
                if 'gallery_v2' in (t.get('url') or '') and t.get('webSocketDebuggerUrl'):
                    ws_url = t['webSocketDebuggerUrl']
                    break
        except Exception:
            pass
        if ws_url:
            break
        time.sleep(0.4)
    if not ws_url:
        print('✗ 拿不到 target')
        return 2

    ws = websocket.create_connection(ws_url, timeout=60)
    mid = [0]

    def ev(expr):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                return m.get('result', {}).get('result', {}).get('value')

    print('=' * 80)
    print(f'E4 H3 假阴性诊断：{a.model}')
    print('=' * 80)

    # 轮询看 H3 何时稳定
    for i in range(a.polls):
        v = ev(PROBE_JS)
        try:
            d = json.loads(v) if isinstance(v, str) else v
        except Exception:
            d = {'raw': str(v)[:100]}
        if d.get('ready'):
            hu = d.get('hitUse')
            print(f'  [poll {i+1}] HITUSE={len(hu) if isinstance(hu,list) else hu} '
                  f'nSettingsHitAreas={d.get("nSettingsHitAreas")} '
                  f'nWithVerts={d.get("nWithVerts")} '
                  f'cux={d.get("cux"):.2f} cuy={d.get("cuy"):.2f}')
            if d.get('firstVert'):
                print(f'             firstVert={d["firstVert"]}')
            if d.get('hitErr'):
                print(f'             hitErr={d["hitErr"]}')
        else:
            print(f'  [poll {i+1}] 未就绪')
        time.sleep(1.2)

    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
