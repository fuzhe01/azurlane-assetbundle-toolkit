#!/usr/bin/env python3
"""排除「测量方法失效」：播动作时那些画布外区的顶点**到底动过没有**。

## 怀疑对象（必须先排除，否则会得出错误结论）
上一步实测：23 个画布外区，播对应动作后仍不进画面。
但有三种可能，只有第三种才是真结论：

| 可能 | 判据 | 若为此则 |
|---|---|---|
| ① 动作根本没播起来 | `pushed=0` 或 `isFinished()=true` | 测量无效，需换方法 |
| ② 播了但推帧没生效 | 顶点坐标前后**完全相同** | 测量无效 |
| ③ 播了、顶点也动了，但仍不进画布 | 坐标有变化但仍在画布外 | **真结论** |

## 关键洞察（这可能改变整个 C4 结论）
Cubism 的 drawable 顶点**只受参数驱动**。`Touch*` 是独立标记件，
如果动作曲线里**没有驱动它顶点位置的那些参数**，顶点就永远不动。

⇒ 那么「静止在画布外、播动作也不进画面」是**设计如此**：
   这些标记件的顶点坐标本身就写死在画布外的固定点（停放位）。

但这也意味着：**它们可能本来就该可点击**（顶点位置只是个"锚点"，
真正的判定可能用别的方式）。这正是用户质疑的核心。

## 本脚本要量
对每个画布外区，播动作前后各采样 N 次：
1. `pushed`（推帧是否成功）
2. 顶点坐标的**最大位移量**（Δ）
3. 是否曾进画布
4. 同时测一个**对照区**（画布内的 TouchDrag15，已知可用）作为阳性参考

用法:
  py -3 scripts/diag/c4_vertex_motion_probe.py --model ougen_8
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
PREF = os.path.join(ROOT, '.diag', 'c4vtx')
BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'

# 一次 RPC 内完成：播动作 → 扫多个进度 → 记录指定 drawable 的几何轨迹
TRACE_JS = r"""(()=>{
  const L = (typeof l2State!=='undefined') ? l2State : null;
  const im = (L&&L.app&&L.app.stage&&L.app.stage.children[0])
             ? L.app.stage.children[0].internalModel : null;
  if(!im) return JSON.stringify({ok:false, why:'no im'});
  const core = im.coreModel;
  const mm = im.motionManager;
  const ppu = im.pixelsPerUnit || 1;
  const cux = im.width/ppu, cuy = im.height/ppu;
  const XMIN=-cux/2, XMAX=cux/2, YMIN=-cuy/2, YMAX=cuy/2;
  const want = WANT;

  // 找当前活动的 motion entry
  // ⚠️ 2026-11-04 修正：正确的 entry 在 **queueManager._motions[0]**，
  //    不是 `motionGroups` 里的静态定义（那是模板，没有 _startTimeSeconds）。
  //    上一版从 motionGroups 找 ⇒ 找不到 ⇒ pushed=0 ⇒ 测量全部无效。
  //    依据：gate_v2_baseline.py 已验证的写法（queueManager._motions[0] + _startTimeSeconds）。
  function activeEntry(){
    try{
      const mm = im.motionManager;
      const qm = mm.queueManager || null;
      const arr = (qm && (qm._motions || qm.motions)) || [];
      const e = arr[0] || null;
      if (e && typeof e._startTimeSeconds === 'number'
             && typeof e._endTimeSeconds === 'number'
             && e._endTimeSeconds > e._startTimeSeconds){
        return {e, dur: e._endTimeSeconds - e._startTimeSeconds,
                g: (mm.state && mm.state.currentGroup) || null};
      }
    }catch(err){}
    // 兜底：旧的 motionGroups 路径
    try{
      const gs = mm.motionGroups || {};
      for (const g in gs){
        for (const e of (gs[g] || [])){
          if (e && typeof e._startTimeSeconds === 'number'
              && typeof e._endTimeSeconds === 'number'
              && e._endTimeSeconds > e._startTimeSeconds
              && e._endTimeSeconds > 0) return {e, dur: e._endTimeSeconds - e._startTimeSeconds, g};
        }
      }
    }catch(err){}
    return null;
  }

  function geomOfId(did){
    let ix = -1;
    try { ix = core.getDrawableIndex(did); } catch(e){}
    if (ix < 0) return null;
    const p = core.getDrawableVertexPositions(ix);
    if (!p || !p.length) return null;
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let k=0;k+1<p.length;k+=2){
      if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
      if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
    }
    return {x0,x1,y0,y1, w:x1-x0, h:y1-y0,
            inCanvas:(x1>=XMIN && x0<=XMAX && y1>=YMIN && y0<=YMAX)};
  }

  // 基线（动作未推进）
  const base = {};
  for (const d of want) base[d] = geomOfId(d);

  // 扫 8 个进度点
  const samples = [];
  let pushed = 0;
  const act = activeEntry();
  if (act){
    for (let k=1;k<=8;k++){
      const pct = k/8;
      // 直接设 _stateTimeSeconds（已验证的写法）；用真实 duration
      act.e._stateTimeSeconds = act.e._startTimeSeconds + act.dur * pct;
      core.update();
      const snap = {pct, pts:{}};
      for (const d of want) snap.pts[d] = geomOfId(d);
      samples.push(snap);
      pushed++;
    }
  }
  return JSON.stringify({ok:true, pushed, group:(act?act.g:null),
                        dur:(act?act.dur:null),
                        canvas:[XMIN,XMAX,YMIN,YMAX], base, samples});
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9770)
    ap.add_argument('--groups', default=None, help='逗号分隔；默认自动取前 N 个')
    ap.add_argument('--max', type=int, default=4)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    prof = os.path.join(PREF, a.model)
    os.makedirs(prof, exist_ok=True)
    pref_esc = PREF.replace('\\', '\\\\')
    ps_kill = ("$ErrorActionPreference='SilentlyContinue';"
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
               f"Where-Object {{ $_.CommandLine -like '*{pref_esc}*' }} | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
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
    while time.time() - t0 < 45:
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

    ws = websocket.create_connection(ws_url, timeout=90)
    mid = [0]

    def ev(expr, timeout_s=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + timeout_s
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return {'__exc': str(r['exceptionDetails'])[:150]}
                return r.get('result', {}).get('value')
        return None

    for _ in range(50):
        time.sleep(0.7)
        if ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
              "const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])"
              "?L.app.stage.children[0].internalModel:null;"
              "return !!(im&&im.coreModel);})()") is True:
            break
    else:
        print('✗ 模型未就绪')
        return 2
    time.sleep(1.5)

    # 冻结 ticker
    ev("(()=>{try{const L=(typeof l2State!=='undefined')?l2State:null;"
       "L.app.ticker.stop();}catch(e){} return 1;})()")
    time.sleep(0.3)

    # 取全部 Touch* 与动作组
    info = ev(r"""(()=>{
      const L=(typeof l2State!=='undefined')?l2State:null;
      const im=L.app.stage.children[0].internalModel;
      const core=im.coreModel;
      const ppu=im.pixelsPerUnit||1;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const XMIN=-cux/2,XMAX=cux/2,YMIN=-cuy/2,YMAX=cuy/2;
      const ids=core._model.drawables.ids;
      const rows=[];
      for(let i=0;i<ids.length;i++){
        const id=String(ids[i]);
        if(!/^Touch/i.test(id)) continue;
        const p=core.getDrawableVertexPositions(i);
        if(!p||!p.length){rows.push({id,noVert:true});continue;}
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let k=0;k+1<p.length;k+=2){
          if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
          if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
        }
        rows.push({id, inCanvas:(x1>=XMIN&&x0<=XMAX&&y1>=YMIN&&y0<=YMAX),
                   x0,x1,y0,y1});
      }
      const groups=Object.keys((im.motionManager||{}).motionGroups||{});
      return JSON.stringify({rows, groups, canvas:[XMIN,XMAX,YMIN,YMAX]});
    })()""")
    try:
        I = json.loads(info) if isinstance(info, str) else info
    except Exception:
        print(f'✗ 读 info 失败: {info}')
        return 2

    inside = [r['id'] for r in I['rows'] if r.get('inCanvas')]
    outside = [r['id'] for r in I['rows'] if not r.get('inCanvas') and not r.get('noVert')]
    print('=' * 92)
    print(f'顶点运动轨迹探针（{a.model}）')
    print('=' * 92)
    print(f'画布 {I["canvas"]}')
    print(f'画布内 {len(inside)} / 画布外 {len(outside)}')

    # 选要测的区：前 max 个画布外 + 1 个画布内对照
    test_ids = outside[:a.max]
    ctrl = inside[0] if inside else None
    if ctrl:
        test_ids = test_ids + [ctrl]

    print(f'\n测试项: {test_ids}')
    print(f'（最后一个是画布内对照，用来证明「测量方法本身有效」）\n')

    # 对每个动作组，跟踪这些区的顶点
    groups = I['groups']
    results = {}
    for g in groups[:6]:
        # startMotion 是 async（要拉 motion3.json）⇒ 必须轮询确认 entry 真的建好，
        # 不能靠固定 sleep。上一版 sleep 0.6s 就测 ⇒ pushed=0（entry 还没建）。
        ev(f"(()=>{{try{{const L=(typeof l2State!=='undefined')?l2State:null;"
           f"L.app.stage.children[0].internalModel.motionManager.startMotion('{g}',0,3);"
           f"}}catch(e){{}} return 1;}})()")
        # 轮询等 entry
        got_entry = False
        for _ in range(12):
            time.sleep(0.5)
            chk = ev(
                "(()=>{"
                "const L=(typeof l2State!=='undefined')?l2State:null;"
                "const mm=L.app.stage.children[0].internalModel.motionManager;"
                "const qm=mm.queueManager||null;"
                "const arr=(qm&&(qm._motions||qm.motions))||[];"
                "const e=arr[0]||null;"
                "if(!e) return 0;"
                "const st=e._startTimeSeconds, en=e._endTimeSeconds;"
                "return (typeof st==='number' && typeof en==='number' && en>st) ? 1 : 0;"
                "})()")
            if chk == 1:
                got_entry = True
                break
        if not got_entry:
            print(f'  {g}: ⚠️ 动作未进入队列（12 次轮询无 entry）')
            continue

        js = TRACE_JS.replace('WANT', json.dumps(test_ids))
        v = ev(js, 30)
        try:
            d = json.loads(v) if isinstance(v, str) else v
        except Exception:
            continue
        if not isinstance(d, dict) or not d.get('ok'):
            print(f'  {g}: 读失败 {str(v)[:80]}')
            continue
        if d.get('pushed', 0) == 0:
            print(f'  {g}: ⚠️ 推帧失败（pushed=0）⇒ 该组测量无效')
            continue
        # 统计每个区的最大位移
        line = [f'  {g}:' ]
        for did in test_ids:
            base = d['base'].get(did) or {}
            maxmove = 0.0
            entered = False
            for s in d['samples']:
                p = (s['pts'] or {}).get(did)
                if not p:
                    continue
                if p['inCanvas']:
                    entered = True
                if base:
                    mv = max(abs(p['x0']-base['x0']), abs(p['y0']-base['y0']))
                    maxmove = max(maxmove, mv)
            tag = '对照' if did == ctrl else ''
            mark = '✅进画布' if entered else ('动' if maxmove > 0.5 else '不动')
            line.append(f'{did}{tag}={mark}(Δ{maxmove:.1f})')
        print(' '.join(line))
        results[g] = d
        sys.stdout.flush()

    # 恢复 + 清理
    ev("(()=>{try{const L=(typeof l2State!=='undefined')?l2State:null;"
       "L.app.ticker.start();}catch(e){} return 1;})()")
    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print('\n' + '=' * 92)
    print('【判读】')
    print('  看「对照」那一项：它是画布内已知可用的区。')
    print('  · 若对照在某个动作下 Δ>0.5 ⇒ 测量方法有效')
    print('  · 若画布外区全部 Δ≈0 ⇒ 这些标记件顶点**不受动作驱动**（写死在停放位）')
    print('  · 若画布外区 Δ 很大但从不进画布 ⇒ 动作会甩动它们，但幅度不足以进画面')
    with open(os.path.join(ROOT, '.diag', f'c4_vertex_motion_{a.model}.json'),
              'w', encoding='utf-8') as f:
        json.dump({'model': a.model, 'info': I, 'results': results}, f,
                  ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
