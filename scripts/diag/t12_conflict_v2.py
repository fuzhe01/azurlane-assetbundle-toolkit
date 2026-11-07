#!/usr/bin/env python3
"""T12 判据 v2：把「写死值」与「moc3 真值域」对齐，只留真冲突。

## 上一版的缺陷
只跟源表 `range`（玩家拖动范围）比 ⇒ 把「写死值=6 超出 range [0,4]」误判成冲突。
**实测 moc3 真值域是 `[0,6]`，6 就是上限** ⇒ 是正常归位，不是冲突。

## 真冲突的定义
```
写死值 V 满足：  moc3.lo < V < moc3.hi     （严格中间，不是边界）
且该参数是玩家可交互参数
⇒ 玩家把参数调到别处，播这个动作时会被拉回 V ⇒ 真冲突
```

## 为什么边界值不算冲突
`V == lo` 或 `V == hi` 表示「这个动作把参数归零/拉满」——
那通常是动作的**有意构图**（例如「抬手时手部归位」），玩家改设置后本来也会这样。

## 实现
1. 离线扫全部 motion，收集「恒定曲线」的 (模型, 参数, 值, 动作)
2. 用运行时读 moc3 的 lo/hi（缓存到文件，避免每模型开一次浏览器）
3. 过滤：只留 `lo < V < hi` 且参数在玩家可交互集
"""
import argparse
import collections
import glob
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')
CACHE = os.path.join(ROOT, '.diag', 'param_range_cache.json')

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))


def curve_const_val(curve):
    seg = curve.get('Segments') or []
    if len(seg) < 2:
        return None
    vals = [seg[1]]
    i = 2
    while i < len(seg):
        t = seg[i]
        if t in (0, 2, 3):
            if i + 2 >= len(seg):
                break
            vals.extend([seg[i + 1], seg[i + 2]])
            i += 3
        elif t == 1:
            if i + 6 >= len(seg):
                break
            vals.extend(seg[i + 1:i + 7])
            i += 7
        else:
            break
    if not vals:
        return None
    lo, hi = min(vals), max(vals)
    return vals[0] if (hi - lo) < 1e-6 else None


def collect_const(models):
    """离线扫全部 motion，返回 {model: {param: [(motion, value)...]}}"""
    out = {}
    for mk in models:
        mdir = os.path.join(L2D, mk, 'motion')
        if not os.path.isdir(mdir):
            continue
        hits = collections.defaultdict(list)
        for f in glob.glob(os.path.join(mdir, '*.motion3.json')):
            try:
                d = json.load(open(f, encoding='utf-8'))
            except Exception:
                continue
            mname = os.path.basename(f).replace('.motion3.json', '')
            for c in d.get('Curves') or []:
                pid = c.get('Id')
                if not pid:
                    continue
                v = curve_const_val(c)
                if v is not None:
                    hits[pid].append((mname, v))
        out[mk] = dict(hits)
    return out


def read_ranges(model, params):
    """开一次浏览器读该模型 params 的 moc3 lo/hi。"""
    import chrome_tree
    import websocket
    import paths as P

    PREF = os.path.join(ROOT, '.diag', 'rng_%s' % model)
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.6)

    port = 9966
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1024,768',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(60):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=120, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return None

    mid = [0]

    def ev(expr, t=30):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return None
                return r.get('result', {}).get('value')
        return None

    for _ in range(40):
        time.sleep(0.7)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 15) is True:
            break
    time.sleep(1.5)

    v = ev(f"""(()=>{{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const out={{}};
      for(const pn of {json.dumps(params)}){{
        const i=c.getParameterIndex(pn);
        out[pn]= i>=0? [+c.getParameterMinimumValue(i), +c.getParameterMaximumValue(i)] : null;
      }}
      return JSON.stringify(out);
    }})()""", 25)

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        return json.loads(v) if isinstance(v, str) else None
    except Exception:
        return None


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t12_conflict_v2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0, help='只处理前 N 个有候选的模型（0=全部）')
    ap.add_argument('--noscreen', action='store_true', help='跳过运行时读值域，只用缓存')
    a = ap.parse_args()

    models = sorted(d for d in os.listdir(L2D) if os.path.isdir(os.path.join(L2D, d)))
    print('=' * 96)
    print(f'T12 判据 v2：真冲突 = 写死值在 moc3 值域**严格内部**（{len(models)} 模型）')
    print('=' * 96)

    const = collect_const(models)
    n_const = sum(len(v) for v in const.values())
    print(f'  离线扫描完成：{n_const} 个「参数-模型」被写死')

    # 玩家可交互参数
    src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
    rows = [v for v in src.values() if isinstance(v, dict)]
    skin = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                       'azdata_ship_skin_template.json'), encoding='utf-8'))
    id2paint = {}
    for k, v in skin.items():
        if isinstance(v, dict):
            try:
                id2paint[int(k)] = (v.get('painting') or '').lower()
            except (TypeError, ValueError):
                pass
    inter = collections.defaultdict(set)
    for r in rows:
        p = r.get('parameter')
        mk = id2paint.get(r.get('ship_skin_id'))
        if not mk:
            continue
        if p and p != 'empty':
            inter[mk].add(str(p))
        at = r.get('action_trigger')
        if isinstance(at, dict) and isinstance(at.get('parameter'), str):
            inter[mk].add(at['parameter'])

    # 候选（写死 且 可交互），按模型分组
    by_model = collections.defaultdict(dict)
    for mk, hits in const.items():
        for pid, lst in hits.items():
            if pid in inter.get(mk, set()):
                vals = sorted({round(v, 4) for _, v in lst})
                by_model[mk][pid] = {'n': len(lst), 'vals': vals,
                                     'acts': [m for m, _ in lst[:3]]}

    print(f'  其中「写死 且 玩家可交互」：{sum(len(v) for v in by_model.values())} 条')
    print(f'  涉及 {len(by_model)} 个模型')

    # 读值域
    cache = {}
    if os.path.isfile(CACHE):
        try:
            cache = json.load(open(CACHE, encoding='utf-8'))
        except Exception:
            cache = {}

    targets = list(by_model.keys())
    if a.limit:
        targets = targets[:a.limit]

    if not a.noscreen:
        for i, mk in enumerate(targets):
            if mk in cache:
                continue
            print(f'  [{i+1}/{len(targets)}] 读 {mk} 的 moc3 值域…', flush=True)
            r = read_ranges(mk, list(by_model[mk].keys()))
            if r:
                cache[mk] = r
                json.dump(cache, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        json.dump(cache, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    # 判定
    print()
    print('=' * 96)
    print('【真冲突清单】（写死值严格落在 moc3 值域内部）')
    print('=' * 96)
    conflict, boundary, unknown, miss = [], [], [], []
    for mk, pm in by_model.items():
        rng = cache.get(mk) or {}
        for pid, info in pm.items():
            rg = rng.get(pid)
            if not rg:
                unknown.append((mk, pid, info['vals']))
                continue
            if isinstance(rg, dict):
                miss.append((mk, pid, info['vals']))
                continue
            lo, hi = rg
            if lo is None or hi is None:
                miss.append((mk, pid, info['vals']))
                continue
            for v in info['vals']:
                if lo < v < hi:
                    conflict.append((mk, pid, v, lo, hi, info['n'], info['acts']))
                    break
            else:
                boundary.append((mk, pid, info['vals'], lo, hi))

    conflict.sort(key=lambda x: -x[5])
    for mk, pid, v, lo, hi, n, acts in conflict:
        print(f'  ⚠️ {mk:<22} {pid:<22} 写死 {v} ∈ ({lo}, {hi})  影响 {n} 个动作  例:{",".join(acts)}')

    print(f'\n  边界值（不算冲突）：{len(boundary)} 条')
    for mk, pid, vals, lo, hi in boundary[:8]:
        print(f'    {mk:<22} {pid:<22} 值={vals} 值域=[{lo},{hi}]')
    if miss:
        print(f'\n  **参数不存在**（名字对不上）：{len(miss)} 条')
        for mk, pid, vals in miss:
            print(f'    {mk:<22} {pid:<22} 写死值={vals}')
    if unknown:
        print(f'\n  值域未知（缓存缺）：{len(unknown)} 条 — 加 --limit 跑或去掉 --noscreen')

    print()
    print('=' * 96)
    print('【结论】')
    print('=' * 96)
    print(f'  真冲突 **{len(conflict)} 条** / 边界值 {len(boundary)} 条 / '
          f'参数不存在 {len(miss)} 条 / 未知 {len(unknown)} 条')
    if not conflict:
        print('  ⇒ **全库没有「写死值落在值域内部」的真冲突**')
        print('     ⇒ T12 的结论是：这个「玩家设置被动作曲线覆盖」的问题**在当前产物里不存在**')
        print('     ⇒ `COSTUME_FOLLOW` 不需要任何配置（与 §243 的实测一致）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
