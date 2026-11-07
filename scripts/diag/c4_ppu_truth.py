#!/usr/bin/env python3
"""量 `im.pixelsPerUnit` 的真值，以及顶点坐标与画布的换算关系。

## 为什么这一步是必须的（上一轮结论已作废）

`c4_bbox_intersect_ab.py` 报了 `N_before=44 → N_after=44`、Δ=0、「判据不误杀」。
**那个结论是假阳性**，因为我在探针里读了 `im.settings.pixelsPerUnit`（不存在）⇒ 兜底 1，
于是把画布算成 `im.width/1 = 8000`。

实测真相：
```
core canvasWidth  = 28.571428571428573
页面 im.width     = 8000    ← 已经是**像素**
Touch* 顶点 x 跨度 = 536.6   ← 占 canvasWidth 的 1878%
```
⇒ 顶点坐标的**单位是「每单位像素」的倒数空间**，与 8000 完全不可比。
我用错单位，得到「44 个框全在画布内」的假象。

## 本脚本要拿到的真值

页面 `gallery_src/index.html` 里所有换算都写 `im.pixelsPerUnit||1`
（属性在 `im` 上，**不在** `im.settings` 上）：
```
L1847  const ppu = im.pixelsPerUnit||1
L1848  const cux = im.width/ppu, cuy = im.height/ppu     // V 空间：画布中心原点、y 向上
L5123  V2S(vx) = r.left + mdl.x + (vx + cux/2)*ppu*s      // V → 屏幕
L5124  Y2V(cy) = cuy/2 - ((cy - r.top) - mdl.y)/(ppu*s)   // 屏幕 → V
```

⇒ 正确的画布范围是 `x∈[-cux/2, cux/2]`、`y∈[-cuy/2, cuy/2]`，其中
`cux = im.width/ppu`、`ppu = im.pixelsPerUnit`。
**必须用这个，不能用 `im.width` 直接当画布宽。**

用法:
  py -3 scripts/diag/c4_ppu_truth.py --port 9520 --ship ougen_8
"""
import os
import sys
import json
import time
import argparse
import subprocess
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    if(!L || !L.app) return JSON.stringify({ok:false, why:'no l2State'});
    const im = L.app.stage.children[0].internalModel;
    const core = im.coreModel;
    const ppu = im.pixelsPerUnit || 1;          // ← 页面自己的写法
    const cux = im.width / ppu, cuy = im.height / ppu;
    const xmin = -cux/2, xmax = cux/2, ymin = -cuy/2, ymax = cuy/2;

    const ids = core._model.drawables.ids;
    const rows = [];
    for(let i=0;i<ids.length;i++){
      const id=String(ids[i]);
      if(!/^Touch/i.test(id)) continue;
      let p=null; try{ p=core.getDrawableVertexPositions(i); }catch(e){}
      if(!p||!p.length) continue;
      let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
      for(let k=0;k+1<p.length;k+=2){
        if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
        if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
      }
      const w=x1-x0, h=y1-y0;
      rows.push({id,x0,y0,x1,y1,w,h,
        intersects: x1>=xmin && x0<=xmax && y1>=ymin && y0<=ymax});
    }
    return JSON.stringify({ok:true,
      imPPU: im.pixelsPerUnit, imW: im.width, imH: im.height,
      settingsPPU: (im.settings&&im.settings.pixelsPerUnit)||null,
      coreCanvasW: (typeof core.getCanvasWidth==='function')? core.getCanvasWidth(): null,
      coreCanvasH: (typeof core.getCanvasHeight==='function')? core.getCanvasHeight(): null,
      cux, cuy, xmin,xmax,ymin,ymax,
      n: rows.length, nOut: rows.filter(r=>!r.intersects).length, rows});
  }catch(e){ return JSON.stringify({ok:false, why:''+e}); }
})()"""

READY_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    const im = (L && L.app && L.app.stage && L.app.stage.children[0])
               ? L.app.stage.children[0].internalModel : null;
    return {hasIM:!!im};
  }catch(e){ return {err:''+e}; }
})()"""


def make_browser(port, url):
    import chrome_tree
    import paths as P
    prof = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         '..', '..', '.diag', 'c4ppu'))
    os.makedirs(prof, exist_ok=True)
    chrome_tree.launch([
        P.CHROME, f'--remote-debugging-port={port}', '--remote-allow-origins=*',
        f'--user-data-dir={prof}', '--no-first-run', '--no-default-browser-check',
        '--headless=new', '--window-size=1600,1000', url,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return prof


def ws_of(port, wait=40):
    for _ in range(wait * 2):
        try:
            for t in json.load(urllib.request.urlopen(
                    f'http://127.0.0.1:{port}/json', timeout=2)):
                if 'gallery_v2' in (t.get('url') or '') and t.get('webSocketDebuggerUrl'):
                    return t['webSocketDebuggerUrl']
        except Exception:
            pass
        time.sleep(0.5)
    return None


class Ws:
    def __init__(self, url):
        from websocket import create_connection
        self.ws = create_connection(url, timeout=60)
        self.mid = 0

    def ev(self, expr):
        self.mid += 1
        self.ws.send(json.dumps({'id': self.mid, 'method': 'Runtime.evaluate',
                                 'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get('id') == self.mid:
                return m.get('result', {}).get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('c4_ppu_truth'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9520)
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--url', default='http://127.0.0.1:8777/gallery_v2/index.html')
    a = ap.parse_args()

    full = f'{a.url}?_t={int(time.time()*1000)}'
    prof = make_browser(a.port, full)
    try:
        ws_url = ws_of(a.port)
        if not ws_url:
            print('✗ 拿不到 target')
            return 2
        w = Ws(ws_url)
        w.ev("(()=>{const q=new URLSearchParams(location.search);"
             f"q.set('ship','{a.ship}');location.search=q.toString();return 1;}})()")
        for _ in range(60):
            time.sleep(0.6)
            v = w.ev(READY_JS)
            if isinstance(v, dict) and v.get('hasIM'):
                break
        else:
            print(f'✗ 未就绪 {v}')
            return 2

        d = json.loads(w.ev(JS) or '{}')
        if not d.get('ok'):
            print(f'✗ 失败: {d}')
            return 2

        print(f'ship = {a.ship}')
        print(f'\n--- 关键量（页面自己的写法 im.pixelsPerUnit）---')
        print(f'  im.pixelsPerUnit        = {d["imPPU"]}')
        print(f'  im.width / im.height    = {d["imW"]} / {d["imH"]}')
        print(f'  im.settings.pixelsPerUnit = {d["settingsPPU"]}   ← 这个字段不存在，我上一版读错')
        print(f'  core.getCanvasWidth()   = {d["coreCanvasW"]}')
        print(f'  core.getCanvasHeight()  = {d["coreCanvasH"]}')
        print(f'\n--- 换算后的画布（cux=imW/ppu）---')
        print(f'  cux = {d["cux"]}   cuy = {d["cuy"]}')
        print(f'  x ∈ [{d["xmin"]:.2f}, {d["xmax"]:.2f}]   y ∈ [{d["ymin"]:.2f}, {d["ymax"]:.2f}]')
        print(f'\n--- Touch* 结果 ---')
        print(f'  共 {d["n"]} 个，**出画布** {d["nOut"]} 个')
        rows = sorted(d['rows'], key=lambda r: -(r['w'] * r['h']))
        print(f'\n{"id":<18} {"x0":>9} {"x1":>9} {"y0":>9} {"y1":>9} {"w":>7} {"h":>7} 相交')
        for r in rows[:25]:
            print(f'{r["id"]:<18} {r["x0"]:>9.2f} {r["x1"]:>9.2f} '
                  f'{r["y0"]:>9.2f} {r["y1"]:>9.2f} {r["w"]:>7.2f} {r["h"]:>7.2f} '
                  f'{r["intersects"]!s:>4}')
        if len(rows) > 25:
            print(f'  … 余 {len(rows)-25} 个')

        outs = [r for r in rows if not r['intersects']]
        print(f'\n=== 结论 ===')
        if outs:
            print(f'  ✅ 静止态就有 {len(outs)} 个区在画布外 ⇒ 若加此判据，它们会**不可点**')
            print(f'     名单: {[r["id"] for r in outs]}')
            print(f'     这正是 §51 说的「停放位」。加判据等于禁用它们 ⇒ 必须先问用户是否接受。')
        else:
            print('  静止态无区在画布外')

        with open('.diag/c4_ppu.json', 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print('\n已写入 .diag/c4_ppu.json')
        w.close()
    finally:
        try:
            import chrome_tree
            print(f'收尾残留 = {len(chrome_tree.processes_for_profile(prof) or [])}')
        except Exception:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
