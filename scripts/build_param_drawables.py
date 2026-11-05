#!/usr/bin/env python3
"""用**几何判据**生成 param_drawables.json：参数 → 它驱动的 drawable 索引。

## 为什么重写（2026-11-03）

上一版按「参数名 vs drawable 名」做语义 token 匹配（`Cloth1` → `cloth`），
实测 90 模型 / 458 参数里 **442 个匹配失败**——moc3 的 drawable 名是 `ArtMesh50`
这类编号，跟参数名毫无关系，语义匹配根本不可行。

## 真判据（可复现，不靠截图）

浏览器里对每个参数做「设 min / 设 max，逐 drawable 比较首顶点位移」：
  位移非零 ⇒ 该 drawable 被这个参数驱动。
不依赖命名、不依赖语义，只看几何事实。

## 用法

    py -3 scripts/build_param_drawables.py --probe   # 起浏览器探针重测
    py -3 scripts/build_param_drawables.py           # 只汇总已有探针结果

探针输出 `.diag/param_drawables_probe.json`，本脚本汇总成
`Output/gallery_v2/param_drawables.json`（前端格式 `{模型key: {参数id: [序号...]}}`）。

⚠️ 只对**磁盘上有 Live2D 产物的模型**探测（当前 3 个：ougen_8 / qiershazhi_2 /
yilishabai_6）。全库 264 个需先跑 `rebuild_live2d_full.py --all` 生成产物。
"""
import os
import sys
import json
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

DST = os.path.join(P.OUT, 'gallery_v2', 'param_drawables.json')
PROBE = os.path.join(P.ROOT, '.diag', 'param_drawables_probe.json')
COSTUME_PATH = os.path.join(P.OUT, 'gallery_v2', 'costume_params.json')


def costume_params_of(model_key):
    """只探测「换装参数」（面板里能点的那批）；全 582 参数探测太慢且无意义。"""
    try:
        d = json.load(open(COSTUME_PATH, encoding='utf-8'))
        return [e['id'] for e in d.get(model_key, [])]
    except Exception:
        return []


PROBE_JS = r"""
(async()=>{
  /* 2026-11-05：`__probeParams` 传 `null` 表示**全部参数**（`--all` 模式）。
     原来只测装扮参数（13~15 个），导致产物从 5.2MB/350键 缩到 96KB/13键（§247）。
     `--all` 会测模型全部参数（最少的也有 158 个、ougen_8 有 582 个）。
     ⚠️ 耗时随参数数线性增长：582 参数 × 6 姿态 × 2 态 ≈ 7000 次快照，
        单模型可能 2~5 分钟。判据必须先小样本（--all + 1 模型）验证。 */
  const IDS0 = window.__probeParams;
  const w = ms => new Promise(r=>setTimeout(r,ms));
  const c = window.__l2ModelRef().internalModel.coreModel;
  const N = c.getDrawableCount();
  let IDS = IDS0;
  if(!IDS || !IDS.length){
    IDS = [];
    for(let i=0;i<c.getParameterCount();i++){
      const ids=c._parameterIds||null;
      IDS.push(ids ? String(ids[i]) : ('Param'+i));
    }
  }
  const snap = ()=>{
    const a = new Float64Array(N*3);
    for(let i=0;i<N;i++){
      let op = 1;
      try{ op = c.getDrawableOpacity(i); }catch(e){}
      try{
        const p = c.getDrawableVertexPositions(i);
        a[i*3]   = p && p.length ? p[0] : 0;
        a[i*3+1] = p && p.length ? p[1] : 0;
      }catch(e){ a[i*3]=0; a[i*3+1]=0; }
      a[i*3+2] = op;
    }
    return a;
  };
  /* ⚠️ 必须在**多个姿态**下测：静止 idle 时很多部件停在画布外。
     实测（ougen_8）只用 idle 会漏掉 Cloth1/BondEyes/BondMouth/MoveCamera/ShowStar
     等 6 个参数 —— 它们驱动的部件在该姿态下不动或不可见。
     ⇒ 逐个参数测两轮：先在当前姿态，再在各分屏/特写动作里各测一次，取并集。 */
  const POSES = ['idle','touch_drag3','touch_idle18','touch_idle14','home','mail'];
  const out = {};
  for(const pid of IDS){ out[pid] = new Set(); }
  for(const pose of POSES){
    try{ if(window.__l2play) window.__l2play(pose); }catch(e){}
    await w(2200);
    for(const pid of IDS){
      const ix = c.getParameterIndex(pid);
      if(ix < 0) continue;
      const lo = c.getParameterMinimumValue(ix), hi = c.getParameterMaximumValue(ix);
      const cur = c.getParameterValueByIndex(ix);
      try{ c.setParameterValueByIndex(ix, lo); c.update(); }catch(e){}
      const A = snap();
      try{ c.setParameterValueByIndex(ix, hi); c.update(); }catch(e){}
      const B = snap();
      for(let i=0;i<N;i++){
        if(Math.abs(A[i*3]-B[i*3]) > 1e-3 || Math.abs(A[i*3+1]-B[i*3+1]) > 1e-3
           || Math.abs(A[i*3+2]-B[i*3+2]) > 0.05) out[pid].add(i);
      }
      try{ c.setParameterValueByIndex(ix, cur); }catch(e){}
    }
    try{ c.update(); }catch(e){}
  }
  const res = {};
  for(const pid of Object.keys(out)){ const arr=[...out[pid]].sort((a,b)=>a-b);
    if(arr.length) res[pid]=arr; }
  return JSON.stringify(res);
})()
"""


def probe_with_cdp(all_params=False, only=None):
    import time
    import urllib.request
    import websocket

    CDP = int(os.environ.get('L2D_CDP_PORT', '9333'))
    BASE = os.environ.get('L2D_URL_BASE', 'http://127.0.0.1:8777')

    l2d_root = os.path.join(P.OUT, 'Live2D')
    models = sorted(d for d in os.listdir(l2d_root) if os.path.isdir(os.path.join(l2d_root, d)))
    if only:
        models = [m for m in models if m == only]
        if not models:
            raise SystemExit(f'✗ Live2D/ 下没有 {only}')
    result = {}
    for mk in models:
        if all_params:
            pids = None                      # None ⇒ 传 null ⇒ PROBE_JS 自己枚举全部参数
            print('  探测 %-16s **全部参数**（--all）…' % mk, flush=True)
        else:
            pids = costume_params_of(mk)
            if not pids:
                print('  %-16s 无换装参数，跳过' % mk)
                continue
            print('  探测 %-16s %d 个参数…' % (mk, len(pids)))
        with urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json/version', timeout=10) as r:
            ver = json.loads(r.read().decode())
        ws = websocket.create_connection(ver['webSocketDebuggerUrl'], timeout=60)
        _id = [0]

        def raw(method, params=None, session=None, timeout=300):
            _id[0] += 1
            msg = {'id': _id[0], 'method': method, 'params': params or {}}
            if session:
                msg['sessionId'] = session
            ws.send(json.dumps(msg))
            t0 = time.time()
            while True:
                if time.time() - t0 > timeout:
                    raise TimeoutError(method)
                m = json.loads(ws.recv())
                if m.get('id') == _id[0]:
                    return m.get('result', {})

        try:
            tid = raw('Target.createTarget', {'url': 'about:blank'})['targetId']
            sid = raw('Target.attachToTarget', {'targetId': tid, 'flatten': True})['sessionId']
            raw('Runtime.enable', session=sid)
            raw('Page.enable', session=sid)
            raw('Page.navigate', {'url': f'{BASE}/gallery_v2/index.html?ship={mk}'}, sid)
            time.sleep(12)
            raw('Runtime.evaluate', {'expression': 'window.__probeParams=null;'
                                     if all_params else
                                     f'window.__probeParams={json.dumps(pids)};'},
                sid)
            r = raw('Runtime.evaluate', {'expression': PROBE_JS, 'returnByValue': True,
                                         'awaitPromise': True}, sid, 600)
            v = r.get('result', {}).get('value')
            if isinstance(v, str):
                try:
                    result[mk] = json.loads(v)
                except Exception:
                    print('     解析失败')
            raw('Target.closeTarget', {'targetId': tid})
        finally:
            ws.close()
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--probe', action='store_true', help='起浏览器探针重新测')
    # 2026-11-05 加：`--all` 测全部参数（恢复 §247 丢失的 350 通用键）
    ap.add_argument('--all', dest='all_params', action='store_true',
                    help='探测全部参数（默认只测装扮参数）')
    ap.add_argument('--only', default=None, help='只测指定模型（先做小样本验证）')
    ap.add_argument('--merge', action='store_true',
                    help='把探针结果**合并**进已有 PROBE，不覆盖（分多次跑时用）')
    args = ap.parse_args()

    if args.probe:
        data = probe_with_cdp(all_params=args.all_params, only=args.only)
        if args.merge and os.path.isfile(PROBE):
            old = json.load(open(PROBE, encoding='utf-8'))
            for k, v in data.items():
                if k in old and isinstance(old[k], dict) and isinstance(v, dict):
                    # 同模型：键并集，值取并集（同一参数两边都有则合并下标）
                    for pk, pv in v.items():
                        if pk in old[k]:
                            old[k][pk] = sorted(set(old[k][pk]) | set(pv))
                        else:
                            old[k][pk] = pv
                else:
                    old[k] = v
            data = old
            print('\n已**合并**进已有探针结果（%d 模型）' % len(data))
        with open(PROBE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        print('\n探针结果已写 %s' % PROBE)
    elif os.path.isfile(PROBE):
        data = json.load(open(PROBE, encoding='utf-8'))
    else:
        sys.exit('缺探针结果：先跑 --probe')

    total = sum(len(v) for v in data.values())
    print('模型 %d / 参数映射 %d' % (len(data), total))
    for k in sorted(data):
        print('  %-16s %d 项' % (k, len(data[k])))
    if not data:
        sys.exit('没有任何映射')
    with open(DST, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print('\n产物: %s (%.1f KB)' % (DST, os.path.getsize(DST) / 1024))
    return 0


if __name__ == '__main__':
    sys.exit(main())
