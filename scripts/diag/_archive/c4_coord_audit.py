#!/usr/bin/env python3
"""C4 坐标空间审计：`getDrawableVertexPositions` 的单位到底是什么，与画布怎么换算。

## 为什么必须查这件事

上一轮测出「`N_before=44 → N_after=44`，Δ=0，判据不误杀」——结论看着漂亮，**但是假的**：

```
画布 W×H = 8000 × 4610            ← 页面 fit 后的本地单位
Touch* 框坐标 ≈ ±3 ~ ±450         ← 与画布差了约 10~1000 倍
⇒ 所有框都躺在画布中心的一小块里 ⇒「相交」永远为真 ⇒ 判据零区分力
```

**根因是我把两个坐标系当成一个。** 必须先量清换算关系，才能谈任何「框是否在画面内」的判据。

## 要回答的三件事

1. `getDrawableVertexPositions` 返回的坐标，其**原点**在哪（画布中心？左下？）
2. 它的**单位**是什么（`ppu` 缩放后的本地单位？还是 moc3 原始单位？）
3. 页面 `geomOf` / `hitAll` 现在用的是哪一套 —— 它显然能正常点击，
   说明**它内部做了换算**，我要复刻那套换算而不是另造一套

## 判据（自证）
对同一批 drawable，同时读：
  · `getDrawableVertexPositions(i)`            —— 顶点
  · `im.coreModel.getCanvasWidth/Height/OriginX/OriginY` —— canvas 信息
  · `im.settings.pixelsPerUnit`、`im.width/height`        —— 页面视图
若 `canvasWidth / (im.width/ppu)` 是一个稳定的非 1 常数，那个常数就是换算因子。

用法:
  py -3 scripts/diag/c4_coord_audit.py --port 9510 --ship ougen_8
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

AUDIT_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    if(!L || !L.app) return JSON.stringify({ok:false, why:'no l2State'});
    const im = L.app.stage.children[0].internalModel;
    const core = im.coreModel;
    const cm = im.coreModel._model || (core._model||{});
    const canv = cm.canvasinfo || (core.canvasinfo) || {};

    const out = {
      ok:true,
      settings: {
        pixelsPerUnit: (im.settings&&im.settings.pixelsPerUnit)||null,
        width: im.width, height: im.height,
        originalWidth: im.originalWidth, originalHeight: im.originalHeight,
      },
      coreCanvas: {
        canvasWidth: (typeof core.getCanvasWidth==='function')? core.getCanvasWidth(): (canv.canvasWidth||null),
        canvasHeight: (typeof core.getCanvasHeight==='function')? core.getCanvasHeight(): (canv.canvasHeight||null),
        canvasOriginX: canv.canvasOriginX!==undefined? canv.canvasOriginX : null,
        canvasOriginY: canv.canvasOriginY!==undefined? canv.canvasOriginY : null,
        pixelsPerUnit: canv.pixelsPerUnit!==undefined? canv.pixelsPerUnit : null,
      },
      derived: {
        W_local: im.width/((im.settings&&im.settings.pixelsPerUnit)||1),
        H_local: im.height/((im.settings&&im.settings.pixelsPerUnit)||1),
      },
      draws: []
    };
    const ids = cm.ids || (core._model&&core._model.drawables&&core._model.drawables.ids);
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
      out.draws.push({id, x0,y0,x1,y1, n:p.length});
    }
    return JSON.stringify(out);
  }catch(e){ return JSON.stringify({ok:false, why:''+e, stack:(''+e.stack).slice(0,300)}); }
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
                                         '..', '..', '.diag', 'c4coord'))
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
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9510)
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
        w.ev(f"(()=>{{const q=new URLSearchParams(location.search);q.set('ship','{a.ship}');location.search=q.toString();return 1;}})()")
        for _ in range(60):
            time.sleep(0.6)
            v = w.ev(READY_JS)
            if isinstance(v, dict) and v.get('hasIM'):
                break
        else:
            print(f'✗ 未就绪 {v}')
            return 2

        d = json.loads(w.ev(AUDIT_JS) or '{}')
        if not d.get('ok'):
            print(f'✗ 审计失败: {d}')
            return 2

        print(f'ship = {a.ship}')
        print(f'\n--- 页面 settings（im）---')
        for k, v in (d['settings'] or {}).items():
            print(f'  {k:16s} = {v}')
        print(f'\n--- core canvasinfo ---')
        for k, v in (d['coreCanvas'] or {}).items():
            print(f'  {k:16s} = {v}')
        print(f'\n--- 推导 ---')
        for k, v in (d['derived'] or {}).items():
            print(f'  {k:16s} = {v}')

        draws = d.get('draws') or []
        print(f'\n--- Touch* 顶点范围（{len(draws)} 个）---')
        if draws:
            allx = [x for r in draws for x in (r['x0'], r['x1'])]
            ally = [y for r in draws for y in (r['y0'], r['y1'])]
            print(f'  x 范围 [{min(allx):.1f}, {max(allx):.1f}]')
            print(f'  y 范围 [{min(ally):.1f}, {max(ally):.1f}]')

        # 换算因子推断
        print('\n=== 坐标系结论 ===')
        cw = (d['coreCanvas'] or {}).get('canvasWidth')
        ch = (d['coreCanvas'] or {}).get('canvasHeight')
        pppu = (d['coreCanvas'] or {}).get('pixelsPerUnit')
        W = (d['derived'] or {}).get('W_local')
        H = (d['derived'] or {}).get('H_local')
        print(f'  core canvasWidth={cw}  canvasHeight={ch}  canvasPPU={pppu}')
        print(f'  页面本地 W_local={W}  H_local={H}')
        if cw and W:
            print(f'  ⇒ canvasWidth / W_local = {cw / W:.4f}')
        if ch and H:
            print(f'  ⇒ canvasHeight / H_local = {ch / H:.4f}')
        if draws and cw:
            allx = [x for r in draws for x in (r['x0'], r['x1'])]
            span = max(allx) - min(allx) or 1
            print(f'  ⇒ Touch* 顶点 x 跨度 = {span:.1f}，占 canvasWidth 的 {span/cw*100:.2f}%')
            print(f'     （若占比很小 ⇒ 顶点确实在画布内的一小块，判据会永远为真）')

        with open('.diag/c4_coord.json', 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print('\n已写入 .diag/c4_coord.json')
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
