#!/usr/bin/env python3
"""C4 落地前的 R1 量化实验：加「顶点包围盒与画布求交」判据，可用区数会怎么变。

## 为什么必须先做这一步

2026-11-04 已发生过一次事故：给 `geomOf` 加「可见性」判据 ⇒ **44 个判定区压到 10 个**。
所以这次**先量数、再决定改不改**（R1：`N_before / N_after / Δ`，|Δ|>10% 必须停）。

## 要回答的问题

| 量 | 含义 |
|---|---|
| `N_before` | 页面当前认定的可用区（`__L2_HITUSE()`，与 `geomOf` 同源） |
| `N_after`  | 再加「包围盒与画布求交」后的可用区数 |
| `Δ`        | 变化率 |

若**静止态**就挡掉一大批 ⇒ 说明 `Touch*` 的框本来就停在画布外
（项目 §51 记载的「停放位」）⇒ 该判据不成立，**不落地**。

## 关键实现约束（都是踩过的坑）

1. 页面状态变量是**局部 `l2State`**，不是 `window.__PIXI_APP__`（我第一版搞错了）
2. 浏览器必须**同进程** `chrome_tree.launch`（Job Object KILL_ON_JOB_CLOSE）
3. target 用 `/json`（不是 `/json/list`），按 URL 含 `gallery_v2` 筛
4. 服务目录是 `Output/` ⇒ URL 必须带 `/gallery_v2/` 前缀
5. 冻结 ticker 后再读，且读两次做阴性对照

用法:
  py -3 scripts/diag/c4_bbox_intersect_ab.py --port 9420 --ship ougen_8
  py -3 scripts/diag/c4_bbox_intersect_ab.py --port 9420 --ship aersasi_3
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

READY_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    const im = (L && L.app && L.app.stage && L.app.stage.children[0])
               ? L.app.stage.children[0].internalModel : null;
    return {hasIM:!!im, hasApp:!!(L&&L.app), l2null:(L===null)};
  }catch(e){ return {err:''+e}; }
})()"""

NAV_JS = """(()=>{
  const q=new URLSearchParams(location.search);
  q.set('ship','{ship}');
  location.search=q.toString();
  return 'nav';
})()"""

FREEZE_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    if(!L || !L.app) return 'no-app';
    L.app.ticker.stop();
    const im = L.app.stage.children[0].internalModel;
    try{ im.breath = null; }catch(e){}
    try{ im.eyeBlink = null; }catch(e){}
    try{ im.physics = null; }catch(e){}
    try{ if(im.focusController) im.focusController.update = ()=>{}; }catch(e){}
    return 'frozen';
  }catch(e){ return 'ERR '+e; }
})()"""

READ_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    if(!L || !L.app) return JSON.stringify({ok:false, why:'no l2State'});
    const im = L.app.stage.children[0].internalModel;
    const core = im.coreModel;
    if(!core) return JSON.stringify({ok:false, why:'no coreModel'});

    const ppu = (im.settings && im.settings.pixelsPerUnit) || 1;
    const W = im.width/ppu, H = im.height/ppu;
    const x_min=-W/2, x_max=W/2, y_min=-H/2, y_max=H/2;

    let before=[];
    try{ before = (window.__L2_HITUSE ? window.__L2_HITUSE() : []); }catch(e){}

    const ids = core._model.drawables.ids;
    const rows=[];
    for(let i=0;i<ids.length;i++){
      const id=String(ids[i]);
      if(!/^Touch/i.test(id)) continue;
      let p=null; try{ p=core.getDrawableVertexPositions(i); }catch(e){}
      let bb=null;
      if(p && p.length){
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let k=0;k+1<p.length;k+=2){
          if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
          if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
        }
        bb={x0,y0,x1,y1,w:x1-x0,h:y1-y0,cx:(x0+x1)/2,cy:(y0+y1)/2};
      }
      const w = bb? bb.w : 0, h = bb? bb.h : 0;
      const nonDegenerate = !!bb && w*h>=1e-6 && Math.min(w,h)>=1e-4;
      const intersects = !!bb && bb.x1>=x_min && bb.x0<=x_max && bb.y1>=y_min && bb.y0<=y_max;
      const centerIn = !!bb && bb.cx>x_min && bb.cx<x_max && bb.cy>y_min && bb.cy<y_max;
      rows.push({i,id,bb,nonDegenerate,intersects,centerIn,
        vis:(()=>{try{return core.getDrawableDynamicFlagIsVisible(i);}catch(e){return null;}})(),
        opac:(()=>{try{return core.getDrawableOpacity(i);}catch(e){return null;}})()});
    }
    return JSON.stringify({ok:true,W,H,x_min,x_max,y_min,y_max,before,rows});
  }catch(e){ return JSON.stringify({ok:false, why:''+e}); }
})()"""


def make_browser(port, url):
    """同进程 launch（Job Object KILL_ON_JOB_CLOSE 会随父进程死杀掉整棵树）。

    ⚠️ `--user-data-dir` **必须绝对路径**：实测传相对路径（`.diag/c4profile`）时
       Edge 不认，于是它复用**用户日常 profile** ⇒ `/json` 出来 7 个日常标签页/扩展，
       我们那个 URL 根本没打开（表现为「拿不到 page webSocketDebuggerUrl」）。
    ⚠️ URL 要带时间戳，否则缓存命中会读到旧 index.js（§209 已踩过）。
    """
    import chrome_tree
    import paths as P
    prof = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         '..', '..', '.diag', 'c4profile'))
    os.makedirs(prof, exist_ok=True)
    assert os.path.isabs(prof), prof
    print(f'profile = {prof}')
    if '?' in url:
        full = f'{url}&_t={int(time.time()*1000)}'
    else:
        full = f'{url}?_t={int(time.time()*1000)}'
    print(f'url = {full}')
    chrome_tree.launch([
        P.CHROME, f'--remote-debugging-port={port}', '--remote-allow-origins=*',
        f'--user-data-dir={prof}', '--no-first-run', '--no-default-browser-check',
        '--headless=new', '--window-size=1600,1000', full,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 启动后立刻打印 /json 实际内容（排查"拿不到 target"是筛错还是没打开）
    import urllib.request
    for i in range(30):
        time.sleep(1.0)
        try:
            lst = json.load(urllib.request.urlopen(
                f'http://127.0.0.1:{port}/json', timeout=2))
            print(f'[json {i+1}] {len(lst)} 个 target:')
            for t in lst:
                print(f'    {t.get("type"):<14} {(t.get("url") or "")[:70]}')
            if any('gallery_v2' in (t.get('url') or '') for t in lst):
                break
        except Exception as e:
            if i % 5 == 0:
                print(f'[json {i+1}] 失败 {type(e).__name__}')
    return prof


def ws_of(port, wait=40):
    """按 URL 含 gallery_v2 筛 target（用 /json，不是 /json/list）。

    ⚠️ 浏览器起来后可能先出现 `edge://sync-confirmation-dialog/` 这类页，
       而真正的 gallery 页有时**不立即出现**，所以要轮询并跳过非 gallery target。
    """
    import urllib.request
    for _ in range(wait * 2):
        try:
            for t in json.load(urllib.request.urlopen(
                    f'http://127.0.0.1:{port}/json', timeout=2)):
                u = t.get('url', '') or ''
                if 'gallery_v2' not in u:
                    continue
                if not t.get('webSocketDebuggerUrl'):
                    continue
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

    def ev(self, expr, await_promise=False):
        self.mid += 1
        self.ws.send(json.dumps({'id': self.mid, 'method': 'Runtime.evaluate',
                                 'params': {'expression': expr, 'returnByValue': True,
                                            'awaitPromise': await_promise}}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get('id') == self.mid:
                r = m.get('result', {}).get('result', {})
                return r.get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def wait_model(w, ship, timeout=60):
    w.ev(NAV_JS.replace('{ship}', ship))
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(0.6)
        v = w.ev(READY_JS)
        if isinstance(v, dict) and v.get('hasIM'):
            return time.time() - t0
    return None


def analyze(d, label):
    rows = d['rows']
    before = d.get('before') or []
    n_nondeg = sum(1 for r in rows if r['nonDegenerate'])
    n_inter = sum(1 for r in rows if r['nonDegenerate'] and r['intersects'])
    n_center = sum(1 for r in rows if r['nonDegenerate'] and r['centerIn'])
    print(f'\n=== {label} ===')
    print(f'画布 x∈[{d["x_min"]:.1f},{d["x_max"]:.1f}]  y∈[{d["y_min"]:.1f},{d["y_max"]:.1f}]')
    print(f'N_before  页面 __L2_HITUSE = {len(before)}')
    print(f'Touch* drawable 总数       = {len(rows)}')
    print(f'  面积非退化               = {n_nondeg}')
    print(f'  非退化 & 包围盒与画布相交 = {n_inter}   ← 候选 N_after')
    print(f'  非退化 & 中心点在画布内   = {n_center}')
    if before:
        delta = n_inter - len(before)
        pct = delta / max(1, len(before)) * 100
        flag = '⚠️ |Δ|>10%，判据不成立，不落地' if abs(pct) > 10 else '✅ 在 10% 内'
        print(f'  Δ = {delta:+d}   变化率 {pct:+.1f}%   {flag}')

    lost = [r for r in rows if r['nonDegenerate'] and not r['intersects']]
    if lost:
        print(f'\n  静止态被「相交」挡掉的 {len(lost)} 个（前 12）:')
        for r in lost[:12]:
            bb = r['bb']
            print(f'    {r["id"]:<18} x[{bb["x0"]:7.1f},{bb["x1"]:7.1f}] '
                  f'y[{bb["y0"]:7.1f},{bb["y1"]:7.1f}] 中心({bb["cx"]:7.1f},{bb["cy"]:7.1f})')
    tiny = [r for r in rows if r['bb'] and r['bb']['w'] < 1 and r['bb']['h'] < 1]
    print(f'\n  尺寸 <1 的标记件 = {len(tiny)}')
    ins = [r for r in rows if r['intersects']]
    outs = [r for r in rows if not r['intersects']]
    print(f'  相交 {len(ins)} / 不相交 {len(outs)}')
    return {'n_before': len(before), 'n_all': len(rows), 'n_nondeg': n_nondeg,
            'n_intersect': n_inter, 'n_center': n_center, 'n_tiny': len(tiny),
            'n_out': len(outs)}


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('c4_bbox_intersect_ab'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9420)
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--out', default='.diag/c4_bbox_ab.json')
    ap.add_argument('--url', default='http://127.0.0.1:8777/gallery_v2/index.html')
    a = ap.parse_args()

    try:
        code = urllib.request.urlopen(a.url, timeout=5).getcode()
        print(f'服务可达 {a.url} → {code}')
    except Exception as e:
        print(f'✗ 服务不可达 {a.url}: {e}')
        print('  先跑 py -3 scripts/diag/ensure_server_l2d.py --check')
        return 2

    prof = make_browser(a.port, a.url)
    try:
        ws_url = ws_of(a.port)
        if not ws_url:
            print('✗ 拿不到 page webSocketDebuggerUrl')
            return 2
        w = Ws(ws_url)
        dt = wait_model(w, a.ship)
        if dt is None:
            print('✗ 模型未就绪')
            return 2
        print(f'模型就绪 {dt:.1f}s')

        print(f'冻结 → {w.ev(FREEZE_JS)}')
        time.sleep(0.5)

        d1 = json.loads(w.ev(READ_JS) or '{}')
        d2 = json.loads(w.ev(READ_JS) or '{}')
        if not d1.get('ok'):
            print(f'✗ 读数失败: {d1}')
            return 2
        st = analyze(d1, f'{a.ship} 静止态')
        same = (d1.get('rows') == d2.get('rows'))
        print(f'\n阴性对照（同状态读两次完全相同）= {same}')
        if not same:
            print('  ⚠️ 状态仍在变 ⇒ 读数不可用作判据')

        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump({'ship': a.ship, 'static': d1, 'summary': st}, f,
                      ensure_ascii=False, indent=1)
        print(f'\n已写入 {a.out}')
        w.close()
    finally:
        try:
            import chrome_tree
            n = len(chrome_tree.processes_for_profile(prof) or [])
            print(f'收尾 profile 残留进程 = {n}')
        except Exception as e:
            print(f'收尾检查跳过: {e}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
