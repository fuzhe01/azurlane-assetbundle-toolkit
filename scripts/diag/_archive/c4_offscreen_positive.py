#!/usr/bin/env python3
"""C4 阳性对照：证明「包围盒与画布求交」判据真的能挡住被动作移出画面的区。

## 为什么需要这一步（R4 三重控制）

`c4_bbox_intersect_ab.py` 已证明**阴性侧**：静止态 `N_before=44 → N_after=44`，Δ=0，
判据不误杀。但那只是「不会弄坏」。R4 还要求**阳性对照**：
必须证明判据**真的能挡住**它该挡的东西，否则等于「加了但永远为真」。

## 关键修正（本轮踩的三个坑，全部写死在这里）

1. **字段名是 `motionGroups`，不是 `_motionsByGroup`**
   —— 全库 20+ 个既有脚本都用 `mm.motionGroups`，我第一版猜错了，读到 0 组。
2. **必须走页面自己的 `window.__l2play`，不能直接 `mm.startMotion`**
   —— 直接调会绕开前端交互层（门控/优先级/回落），实测会得到假阴性。
   只有页面没有该入口时才回退到 `mm.startMotion`，并标注 `fallback`。
3. **推帧用真源 `_stateTimeSeconds - _startTimeSeconds`**
   —— `_currentTime` 属于 `CubismBreath`；`_userTimeSeconds` 在 `queueManager` 上且恒 0。

## 判据
- **阳性**：至少一个动作能让某些 `Touch*` 区跑出画布
- 若一个都没有 ⇒ 判据处于「永远为真」状态，**等于无效**，不能落地

用法:
  py -3 scripts/diag/c4_offscreen_positive.py --port 9500 --ship ougen_8
  py -3 scripts/diag/c4_offscreen_positive.py --port 9500 --ship ougen_8 --groups touch_drag1,touch_idle14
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
    return {hasIM:!!im, hasApp:!!(L&&L.app),
            groups:(im&&im.motionManager&&im.motionManager.motionGroups)
                   ? Object.keys(im.motionManager.motionGroups).length : -1};
  }catch(e){ return {err:''+e}; }
})()"""

FREEZE_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    L.app.ticker.stop();
    const im = L.app.stage.children[0].internalModel;
    try{ im.breath = null; }catch(e){}
    try{ im.eyeBlink = null; }catch(e){}
    try{ im.physics = null; }catch(e){}
    try{ if(im.focusController) im.focusController.update = ()=>{}; }catch(e){}
    return 'frozen';
  }catch(e){ return 'ERR '+e; }
})()"""

GROUPS_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    const im = L.app.stage.children[0].internalModel;
    const gs = Object.keys((im.motionManager||{}).motionGroups||{});
    return JSON.stringify({ok:true, groups:gs});
  }catch(e){ return JSON.stringify({ok:false, why:''+e}); }
})()"""


def play_js(group):
    """走页面入口 __l2play；没有就回退 startMotion 并标注。"""
    return """(async()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    const im = L.app.stage.children[0].internalModel;
    const g = '%s';
    if (typeof window.__l2play === 'function') {
      try{ await window.__l2play(g); return 'page'; }catch(e){}
    }
    try{ im.motionManager.startMotion(g, 0, 3); return 'fallback'; }
    catch(e){ return 'ERR '+e; }
  }catch(e){ return 'ERR '+e; }
})()""" % group


def read_js(pct):
    """推进到指定进度并读全部 Touch* 包围盒。一次 RPC 内完成。"""
    return """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    if(!L || !L.app) return JSON.stringify({ok:false, why:'no l2State'});
    const im = L.app.stage.children[0].internalModel;
    const core = im.coreModel;
    const mm = im.motionManager;
    const ppu = (im.settings && im.settings.pixelsPerUnit) || 1;
    const W = im.width/ppu, H = im.height/ppu;
    const x_min=-W/2, x_max=W/2, y_min=-H/2, y_max=H/2;

    // 推帧真源：_stateTimeSeconds - _startTimeSeconds
    let pushed=0, gname=null;
    const qm = mm._queueManager || mm.queueManager;
    try{
      const groups = mm.motionGroups || {};
      for(const g in groups){
        const arr = groups[g]||[];
        for(const e of arr){
          if(e && typeof e.isFinished==='function' && !e.isFinished()
             && e._startTimeSeconds>=0 && e.duration>0){
            e._stateTimeSeconds = e._startTimeSeconds + e.duration * PCT;
            pushed++; gname=g;
            break;
          }
        }
        if(pushed) break;
      }
    }catch(e){}
    // 兜底：用 queueManager 的当前条目
    if(!pushed && qm){
      try{
        const cm = (qm._motions||[]).find(m=>m && !m.isFinished());
        if(cm && cm.duration>0){
          cm._stateTimeSeconds = cm._startTimeSeconds + cm.duration * PCT;
          pushed++;
        }
      }catch(e){}
    }
    core.update();

    const ids = core._model.drawables.ids;
    const out=[];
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
      out.push({id,x0,y0,x1,y1,w,h,
        nonDegenerate: w*h>=1e-6 && Math.min(w,h)>=1e-4,
        intersects: x1>=x_min && x0<=x_max && y1>=y_min && y0<=y_max});
    }
    return JSON.stringify({ok:true, group:gname, pushed, W,H,
                          nOut:out.filter(r=>!r.intersects).length,
                          nAll:out.length, rows:out});
  }catch(e){ return JSON.stringify({ok:false, why:''+e}); }
})()""".replace('PCT', str(pct))


def make_browser(port, url):
    import chrome_tree
    import paths as P
    prof = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         '..', '..', '.diag', 'c4pos'))
    os.makedirs(prof, exist_ok=True)
    assert os.path.isabs(prof)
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
        self.ws = create_connection(url, timeout=90)
        self.mid = 0

    def ev(self, expr):
        self.mid += 1
        self.ws.send(json.dumps({'id': self.mid, 'method': 'Runtime.evaluate',
                                 'params': {'expression': expr, 'returnByValue': True,
                                            'awaitPromise': True}}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get('id') == self.mid:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return 'EXC ' + str(r['exceptionDetails'])[:200]
                return r.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9500)
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--groups', default=None)
    ap.add_argument('--max', type=int, default=8)
    ap.add_argument('--url', default='http://127.0.0.1:8777/gallery_v2/index.html')
    a = ap.parse_args()

    full = f'{a.url}?_t={int(time.time()*1000)}'
    prof = make_browser(a.port, full)
    try:
        ws_url = ws_of(a.port)
        if not ws_url:
            print('✗ 拿不到 target（先确认内存 >1GB、端口未被占）')
            return 2
        w = Ws(ws_url)
        w.ev(f"(()=>{{const q=new URLSearchParams(location.search);q.set('ship','{a.ship}');location.search=q.toString();return 1;}})()")
        for _ in range(60):
            time.sleep(0.6)
            v = w.ev(READY_JS)
            if isinstance(v, dict) and v.get('hasIM'):
                break
        else:
            print(f'✗ 模型未就绪: {v}')
            return 2
        print(f'模型就绪，动作组 = {v.get("groups")}')
        print(f'冻结 → {w.ev(FREEZE_JS)}')

        g = json.loads(w.ev(GROUPS_JS) or '{}')
        gs = g.get('groups') or []
        print(f'motionGroups 共 {len(gs)} 个')

        if a.groups:
            pick = [x.strip() for x in a.groups.split(',') if x.strip()]
        else:
            cand = [x for x in gs if x.startswith('touch_')]
            pick = (cand or gs)[:a.max]
        print(f'测试: {pick}')

        base = json.loads(w.ev(read_js(0.0)) or '{}')
        if not base.get('ok'):
            print(f'✗ 基线失败: {base}')
            return 2
        print(f'\n基线（不播动作）: Touch* {base["nAll"]} 个，出画布 {base["nOut"]}')

        results = []
        for grp in pick:
            how = w.ev(play_js(grp))
            if not (str(how) == 'page' or str(how) == 'fallback'):
                print(f'  {grp:<18} 启动失败: {how}')
                continue
            time.sleep(0.8)   # startMotion 是 async（要拉 motion3.json）
            best = None
            for pct in (0.25, 0.5, 0.75, 1.0):
                d = json.loads(w.ev(read_js(pct)) or '{}')
                if not d.get('ok'):
                    continue
                if best is None or d['nOut'] > best['nOut']:
                    best = d
                    best['pct'] = pct
            if not best:
                print(f'  {grp:<18} 读数失败')
                continue
            outs = [r['id'] for r in best['rows'] if not r['intersects']]
            results.append({'group': grp, 'how': how, 'pct': best['pct'],
                            'n_out': best['nOut'], 'n_all': best['nAll'],
                            'out_ids': outs})
            mark = ' ★' if best['nOut'] else ''
            print(f'  {grp:<18} [{how}] pct={best["pct"]:<5} 出画布 {best["nOut"]:>3}/{best["nAll"]:>3}{mark}'
                  + (f' → {outs[:5]}' if outs else ''))

        print('\n=== 阳性对照结论 ===')
        any_out = [r for r in results if r['n_out']]
        print(f'测 {len(results)} 个动作，{len(any_out)} 个让至少一个区跑出画布')
        if any_out:
            mx = max(any_out, key=lambda r: r['n_out'])
            print(f'  最强: {mx["group"]} 移出 {mx["n_out"]}/{mx["n_all"]} → {mx["out_ids"]}')
            print('  ✅ 判据有效（确实存在被动作移出画面的区）')
        else:
            print('  ⚠️ 没有任何动作让区出画布 ⇒ 判据永远为真 = 无效')

        with open('.diag/c4_pos.json', 'w', encoding='utf-8') as f:
            json.dump({'ship': a.ship, 'baseline': base, 'results': results},
                      f, ensure_ascii=False, indent=1)
        print('已写入 .diag/c4_pos.json')
        w.close()
    finally:
        try:
            import chrome_tree
            print(f'收尾 profile 残留 = {len(chrome_tree.processes_for_profile(prof) or [])}')
        except Exception as e:
            print(f'收尾跳过: {e}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
