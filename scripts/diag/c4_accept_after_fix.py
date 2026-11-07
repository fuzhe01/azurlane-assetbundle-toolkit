#!/usr/bin/env python3
"""C4 修复后的运行时验收：确认「画布内 11 个能点、画布外 33 个不能点」。

## 判据（三条独立证据）
1. `__L2_HITUSE()` == 11（且这 11 个恰是画布内的那批）
2. `__L2_HITALL(x,y)` 在画布中心/各区中心附近**能返回区**
3. 点击画布外那些坐标（对着原停放位方向）**不返回任何区**

⚠️ 本脚本必须用**正确 ppu**（`im.pixelsPerUnit`），不能用 `im.settings.pixelsPerUnit`
（那个字段不存在，上一版因此把画布算成 8000 宽，得出反向结论）。

用法:
  py -3 scripts/diag/c4_accept_after_fix.py --port 9540 --ship ougen_8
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

# 正确 ppu + 画布内区清单 + 命中测试
CHECK_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    if(!L || !L.app) return JSON.stringify({ok:false, why:'no l2State'});
    const im = L.app.stage.children[0].internalModel;
    const core = im.coreModel;
    const ppu = im.pixelsPerUnit || 1;            // ★ 正确字段
    const cux = im.width/ppu, cuy = im.height/ppu;
    const XMIN=-cux/2,XMAX=cux/2,YMIN=-cuy/2,YMAX=cuy/2;

    const use = (window.__L2_HITUSE ? window.__L2_HITUSE() : []);
    const off = (window.__l2OffCanvas || []).slice();

    // 每个「可用区」的几何中心，拿去点一下自检
    const probes = [];
    const ids = core._model.drawables.ids;
    const byName = {};
    for(let i=0;i<ids.length;i++){ byName[String(ids[i]).toLowerCase()] = i; }
    for(const nm of use){
      const ix = byName[String(nm).toLowerCase()];
      if(ix===undefined) continue;
      let p=null; try{ p=core.getDrawableVertexPositions(ix); }catch(e){}
      if(!p||!p.length) continue;
      let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
      for(let k=0;k+1<p.length;k+=2){
        if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
        if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
      }
      const cx=(x0+x1)/2, cy=(y0+y1)/2;
      let hit=null;
      try{ hit = (window.__L2_HITALL ? window.__L2_HITALL(cx,cy) : null); }catch(e){}
      probes.push({name:nm, cx, cy, hits:hit, selfHit: Array.isArray(hit)? hit.some(h=>String(h).toLowerCase()===String(nm).toLowerCase()) : null});
    }

    // 反向：点画布外几个停放位坐标，应返回空
    const OUT_PTS = [[-406.85,-1.61],[-283,-129],[-448,-123],[-240,0],[87,42],[73,-109]];
    const outProbes = OUT_PTS.map(p=>{
      let hit=null; try{ hit = (window.__L2_HITALL ? window.__L2_HITALL(p[0],p[1]) : null); }catch(e){}
      return {x:p[0], y:p[1], hits:hit};
    });

    return JSON.stringify({ok:true, ppu, cux, cuy, canvas:[XMIN,XMAX,YMIN,YMAX],
      nUse: use.length, use,
      nOff: off.length,
      probes, outProbes});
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

FREEZE_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    L.app.ticker.stop();
    const im = L.app.stage.children[0].internalModel;
    try{ im.breath=null; }catch(e){}
    try{ im.eyeBlink=null; }catch(e){}
    try{ im.physics=null; }catch(e){}
    try{ if(im.focusController) im.focusController.update=()=>{}; }catch(e){}
    return 'frozen';
  }catch(e){ return 'ERR '+e; }
})()"""


def make_browser(port, url):
    import chrome_tree
    import paths as P
    prof = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         '..', '..', '.diag', 'c4acc'))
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
    if probe_guard and not probe_guard.acquire('c4_accept_after_fix'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9540)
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
            print('✗ 模型未就绪')
            return 2
        print(f'模型就绪；冻结 → {w.ev(FREEZE_JS)}')
        time.sleep(0.4)

        d = json.loads(w.ev(CHECK_JS) or '{}')
        if not d.get('ok'):
            print(f'✗ 失败: {d}')
            return 2

        print(f'\nppu = {d["ppu"]}   cux×cuy = {d["cux"]:.2f}×{d["cuy"]:.2f}')
        print(f'画布 x∈[{d["canvas"][0]:.2f},{d["canvas"][1]:.2f}] '
              f'y∈[{d["canvas"][2]:.2f},{d["canvas"][3]:.2f}]')

        print(f'\n=== 判据 1：可用区数 ===')
        print(f'  __L2_HITUSE() = {d["nUse"]}   （修复前是 44，期望 11）'
              f'  {"✅" if d["nUse"] == 11 else "⚠️"}')
        print(f'  被画布外判据挡掉 = {d["nOff"]} 个')

        print(f'\n=== 判据 2：可用区能自命中（点它自己中心要能返回它）===')
        ok = 0
        bad = []
        for p in d['probes']:
            good = bool(p.get('selfHit'))
            if good:
                ok += 1
            else:
                bad.append(p)
        print(f'  自命中 {ok}/{len(d["probes"])}  {"✅" if ok == len(d["probes"]) else "⚠️"}')
        for p in d['probes']:
            mark = '✅' if p.get('selfHit') else '❌'
            print(f'    {p["name"]:<16} 中心({p["cx"]:7.2f},{p["cy"]:7.2f}) '
                  f'命中 {p["hits"]} {mark}')
        if bad:
            print(f'  ⚠️ 未自命中的 {len(bad)} 个: {[b["name"] for b in bad]}')

        print(f'\n=== 判据 3：点画布外的停放位坐标，必须返回空 ===')
        allEmpty = True
        for p in d['outProbes']:
            h = p.get('hits') or []
            empty = (len(h) == 0)
            if not empty:
                allEmpty = False
            print(f'    ({p["x"]:8.1f},{p["y"]:8.1f}) → {h if h else "（空）"} '
                  f'{"✅" if empty else "❌ 还能命中！"}')
        print(f'  {"✅ 停放位已全部失效" if allEmpty else "❌ 仍有停放位能命中"}')

        verdict = (d['nUse'] == 11 and ok == len(d['probes']) and allEmpty)
        print(f'\n=== 总判定: {"✅ 通过" if verdict else "❌ 未通过"} ===')

        with open('.diag/c4_accept.json', 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print('已写入 .diag/c4_accept.json')
        w.close()
        return 0 if verdict else 1
    finally:
        try:
            import chrome_tree
            print(f'收尾残留 = {len(chrome_tree.processes_for_profile(prof) or [])}')
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
