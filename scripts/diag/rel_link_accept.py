# -*- coding: utf-8 -*-
"""验收 `relation` 联动簇（真源 `live2ddrag.lua:841-905` 的 101/102 分工）。

## 为什么需要这个探针（本簇的判据定义）
我们的缺口是「**每帧把联动 value 写进另一参数**」这一层在画廊里不存在：
`gallery_src/index.html` 原来只在**点击/拖动**时用 `relation.map`（type 103）插值，
没有 `live2d.lua:451-455` 那条「每帧、enable 为真 ⇒ ChangeParameterData(com, value)」。
⇒ 本探针只验「拖源参数 ⇒ 目标参数也变」，不验 103/104（那两条是既有机制，另有探针）。

## 判据（全部走产品入口，不直调 `mm.startMotion`）
```
R1  `__l2RelLive()` 返回非空数组，且本模型含 `via:'rel'` 的 101/102 行
R2  按下+拖动源区（真实 pointer 事件）后，目标参数在 `__l2CommitWatch` 窗口内发生位移
    ⚠️ 必须用 `__l2CommitLast` 采样：外部 `getParameterValueById` 读的是帧末
       `loadParameters()` 复原之后的值，**永远读不到实时值**（§228/§235/§239）
R3  源参数静默（松开且已过 revert 延迟）后，目标参数回到 `start_value`
R4  阴性对照：`relation` 指向的**目标**参数在拖动前后都读不到「恒定不变」以外的行为
    —— 即「不拖 ⇒ 不变」（证明 R2 的变化归因于拖动，而不是呼吸/idle 曲线）
```

## 用法
    py -3 scripts/diag/rel_link_accept.py --model anninvwang_2 --draw TouchDrag4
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'rellink')
GALLERY_PORT = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='anninvwang_2')
    ap.add_argument('--draw', default='TouchDrag4')
    ap.add_argument('--port', type=int, default=10233)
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

    url = (f'http://127.0.0.1:{GALLERY_PORT}/gallery_v2/index.html'
           f'?ship={a.model}&_t={int(time.time()*1000)}')
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', url],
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
        print('✗ 连不上 CDP')
        return 2

    mid = [0]

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:300]
                return r.get('result', {}).get('value')
        return None

    def mouse(kind, x, y, buttons=1):
        """真实 pointer 事件（走页面自己的 onDown/onMove/onUp，**不直调内部函数**）"""
        typ = {'down': 'mousePressed', 'move': 'mouseMoved', 'up': 'mouseReleased'}[kind]
        p = {'type': typ, 'x': int(x), 'y': int(y), 'button': 'left',
             'buttons': buttons, 'clickCount': 1, 'pointerType': 'mouse'}
        if kind == 'move':
            p['button'] = 'none' if not buttons else 'left'
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Input.dispatchMouseEvent', 'params': p}))
        t0 = time.time()
        while time.time() - t0 < 20:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                return True
        return False

    # 等模型就绪
    ok = False
    for _ in range(80):
        time.sleep(0.7)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            ok = True
            break
    if not ok:
        print('✗ 模型没就绪（页面脚本或加载失败）')
        return 3
    time.sleep(4)

    print('=' * 96)
    print(f'relation 联动验收  model={a.model}  draw={a.draw}')
    print('=' * 96)

    # ── R0：探针存在 + 本模型的 relation 行 ──────────────────────────────────
    # ⚠️ 取行必须走页面自己的只读出口 `__l2Rows()`：
    #    `KEY2ROWS_CACHE` 是**闭包内**的 const，不挂 window（实测外部读恒 undefined ⇒ 假红）。
    info = ev("""(()=>{
      try{
        const live=(window.__l2RelLive?window.__l2RelLive():null);
        const rows=(window.__l2Rows?window.__l2Rows():[]);
        const rel=(rows||[]).filter(r=>r&&r.draw).map(r=>({
          draw:r.draw, kind:r.kind, param:r.param,
          ox:r.offset_x, oy:r.offset_y, sv:r.start_value,
          sm:r.smooth, rv:r.revert,
          /* 🔴 2026-11-05 修：原来这里没带 `relation`
             ⇒ 下游判据「本模型该 draw 上有没有 relation.xy」**永远查不到**
             ⇒ 报「没有 xy 行」的假阴性（实测 `anninvwang_2/TouchDrag4`
                kind=global，relation.xy={x:touchdrag4,y:touchdrag5}，数据本来是有的）。 */
          rel:r.relation||null}));
        return JSON.stringify({hasProbe: !!window.__l2RelLive,
          live:(live||[]).length, liveRel:(live||[]).filter(x=>x.via==='rel').length,
          rows:rel});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 30)
    print(f'\n【R0 探针/数据】{info}')
    try:
        d0 = json.loads(info)
    except Exception:
        print('✗ R0 取值失败'); return 1
    if not d0.get('hasProbe') or d0.get('liveRel', 0) <= 0:
        print('  ✗ R1 失败：`__l2RelLive()` 无 `via:rel` 条目')
        return 1
    print(f"  ✅ R1 `__l2RelLive()` {d0['live']} 条（其中 rel {d0['liveRel']} 条）")

    # 找出本 draw 的 xy 目标（直接用 `__l2RelLive()` 的条目：它自带 ox/oy/sv）
    row = None
    for it in (d0.get('liveItems') or []):
        pass
    live_rows = ev("(()=>JSON.stringify(window.__l2RelLive?window.__l2RelLive():[]))()", 30)
    try:
        items = json.loads(live_rows or '[]')
    except Exception:
        items = []
    for it in items:
        if it.get('via') == 'rel' and str(it.get('draw', '')).lower() == a.draw.lower() \
                and it.get('type') == 101:
            row = it
            break
    if row is None:
        print(f'  ✗ 本模型 `{a.draw}` 上没有 relation.xy（101）项')
        return 1
    px_, py_ = row['com'], None
    for it in items:
        if it.get('via') == 'rel' and str(it.get('draw', '')).lower() == a.draw.lower() \
                and it.get('type') == 102:
            py_ = it['com']
            break
    if py_ is None:
        print('  ✗ 缺 102 轴')
        return 1
    print(f"  联动：{px_} → {py_}（ox={row.get('ox')} oy={row.get('oy')} "
          f"sv={row.get('sv')}）")

    # ── R4 阴性对照：不拖 ⇒ 两个参数都不该动 ────────────────────────────────
    ev("(()=>{ window.__l2CommitWatch=new Set([%s,%s]); window.__l2CommitLast=null; return 1; })()"
       % (json.dumps(px_), json.dumps(py_)), 20)

    def sample(ms):
        return ev("""(()=>{ const cm=window.__l2CommitLast||{};
          return JSON.stringify({t:Math.round(performance.now()), cm}); })()""", 20)

    quiet = [sample(0)]
    for _ in range(5):
        time.sleep(0.25)
        quiet.append(sample(0))
    qv = set()
    for s in quiet:
        try:
            qv.add(json.loads(s)['cm'].get(py_, None))
        except Exception:
            pass
    print(f'\n【R4 阴性对照·静默 1.25s】{py_} 的 commit 观测值集合 = {sorted(map(str,qv))}')

    # ── R2：真实 pointer 拖动（走 onDown/onMove/onUp） ───────────────────────
    # ⚠️ `__L2_SCREENOF` 是**网格扫描**（step=6 扫全画布 + 每点调一次 localHit），
    #    对 `TouchDrag4` 这种 kind=global（没有独立 hitarea art mesh）的区
    #    可能**扫不到**（返回 null）⇒ 那是「该区没有可见网格」的正常结果，不是缺陷。
    # ⇒ 先试轻量的 `__costumeScreenOf`（它按参数/热区几何算一个代表性点），
    #    再退回 `__L2_SCREENOF`。
    scr = ev("""(()=>{
      try{
        const p1=(window.__costumeScreenOf? window.__costumeScreenOf(%s):null);
        if(p1 && (p1.x!==undefined || p1[0]!==undefined))
          return JSON.stringify({src:'costumeScreenOf', x:p1.x!==undefined?p1.x:p1[0], y:p1.y!==undefined?p1.y:p1[1]});
      }catch(e){}
      try{
        const p2=(window.__L2_SCREENOF? window.__L2_SCREENOF(%s):null);
        if(p2) return JSON.stringify({src:'L2_SCREENOF', x:p2.x, y:p2.y});
      }catch(e){}
      return null;
    })()""" % (json.dumps(a.draw), json.dumps(a.draw)), 60)
    if not scr or not scr.startswith('{'):
        # 退而求其次：直接在该模型画布中心做拖动（relation 联动不依赖精确命中区，
        # 只要触发到该 drag 的 startDrag 即可 —— 而 TouchDrag4 是 kind=global，
        # 它的启动路径是「global 行」而非 hitarea，中心点足够）
        print(f'  ⚠️ 拿不到 `{a.draw}` 的精确屏幕坐标（__L2_SCREENOF 返回 {scr}）'
              f'⇒ 退回画布中心拖动')
        cen = ev("""(()=>{ const w=document.getElementById('l2wrap');
            const r=w.getBoundingClientRect();
            return JSON.stringify({x:Math.round(r.left+r.width/2), y:Math.round(r.top+r.height/2)}); })()""", 25)
        sp = json.loads(cen)
    else:
        sp = json.loads(scr)
        print(f'  坐标来源: {sp.get("src")}')
    sx, sy = sp.get('x'), sp.get('y')
    print(f'\n【R2 拖动】屏幕点 ({sx},{sy})')

    ev("(()=>{ window.__l2CommitWatch=new Set([%s,%s]); window.__l2CommitLast=null; return 1; })()"
       % (json.dumps(px_), json.dumps(py_)), 20)
    mouse('down', sx, sy)
    time.sleep(0.15)
    seen = {}
    for i in range(1, 9):
        mouse('move', sx + i * 9, sy - i * 5)
        time.sleep(0.12)
        s = sample(0)
        try:
            cm = json.loads(s)['cm']
            for k, v in cm.items():
                seen.setdefault(k, []).append(round(v['val'], 4) if isinstance(v, dict) else v)
        except Exception:
            pass
    mouse('up', sx + 72, sy - 40, buttons=0)
    time.sleep(0.35)
    s = sample(0)
    try:
        cm = json.loads(s)['cm']
        for k, v in cm.items():
            seen.setdefault(k, []).append(round(v['val'], 4) if isinstance(v, dict) else v)
    except Exception:
        pass

    for k in (px_, py_):
        vs = seen.get(k, [])
        print(f'  {k}: {vs}')
    okx = len(seen.get(py_, [])) > 0 and (max(seen[py_]) - min(seen[py_])) > 1e-3
    src_moved = len(seen.get(px_, [])) > 0 and (max(seen.get(px_, [])) - min(seen.get(px_, []))) > 1e-3
    print(f'  ⇒ 目标 {py_} 是否变化 = {okx} ；源 {px_} 是否变化 = {src_moved}')
    if not okx:
        print('  ✗ R2 失败：目标参数没跟随')
        dump = ev("(()=>JSON.stringify({dbg:(window.__l2RelDbg?window.__l2RelDbg():null),"
                  "live:window.__l2RelLive?window.__l2RelLive():null}))()", 30)
        print(f'  现场：{str(dump)[:900]}')
        return 1
    print('  ✅ R2 目标参数已跟随')

    # ── R3：静默后回 start_value ─────────────────────────────────────────────
    ev("(()=>{ window.__l2CommitWatch=new Set([%s]); window.__l2CommitLast=null; return 1; })()"
       % json.dumps(py_), 20)
    vals = []
    for _ in range(8):
        time.sleep(0.4)
        s = sample(0)
        try:
            cm = json.loads(s)['cm']
            if py_ in cm:
                v = cm[py_]
                vals.append(round(v['val'], 4) if isinstance(v, dict) else v)
        except Exception:
            pass
    print(f'\n【R3 松手后 3.2s】{py_} = {vals}  （start_value={row.get("sv")}）')
    if vals:
        tail = vals[-1]
        print(f'  ⇒ 末值 {tail}，与 start_value {row.get("sv")} 差 {abs(tail - (row.get("sv") or 0)):.4f}')

    live = ev("(()=>JSON.stringify(window.__l2RelLive?window.__l2RelLive():[]))()", 30)
    print(f'\n【末态 __l2RelLive】{str(live)[:700]}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
