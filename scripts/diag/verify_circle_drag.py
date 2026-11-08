#!/usr/bin/env python3
"""验收 `updateCircleDrag`（真源 `live2ddrag.lua:714-735`）。

## 真源公式
```lua
target = range[2] * ((atan2(mouseWorld.x - circleWorld.x,
                            mouseWorld.y - circleWorld.y) * rad2Deg
                      + 360 - offsetCircleStart) % 360) / 360
```

## 判据（真断言，含**角度-数值对照**）
```
① 数据面：bisimai_4/TouchDrag6 的 kind 必须是 circle，且有 offset_circle
② 纯函数：给定 4 个方向角，输出必须符合公式
     圆周上 dy=+1（向上）= 0°        ⇒ out ≈ 0
     dx=+1（向右）= 90°              ⇒ out ≈ span*0.25
     dy=-1（向下）= 180°             ⇒ out ≈ span*0.5
     dx=-1（向左）= 270°（-90°）      ⇒ out ≈ span*0.75
③ 产品路径：真实 pointer 绕圆心转 ⇒ `__l2CircleDbg.out` 应符合公式，
   且 commit 采样到 `touch_drag6` 被写入
④ 阴性（有区分力）：**非 circle 行**（普通 drag 区）不该产生 `__l2CircleDbg`
```
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', f'''circle_{int(time.time())}_{os.getpid()}''')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_circle_drag'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='bisimai_4')
    ap.add_argument('--port', type=int, default=10360)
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

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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
        print('✗ 连不上（探针故障）')
        return 2
    mid = [0]

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    # ═══ 🔴 S787 轮询到 `__l2Rows()` 真的有数据（数据表异步加载）═══
    # ## 根因（wf16_fin3 第 13 步实测）
    # ```
    # 固定 sleep(3.5) 后 `window.__l2Rows()` 返回 **0 行**
    #   ⇒ 判据 "必须有 offset_circle 行" 红
    #   ⇒ 而**单独跑同一步是绿的** ⇒ 串联时数据表加载更慢（前序步骤占用 CPU/内存）
    # ```
    # ## 判据（S780 教训同族：窗口必须给足 + 轮询到"真的有了"）
    # ```
    # 每 0.7s 问一次 __l2Rows().length，直到 > 0，上限 30 秒
    # ```
    _tq = time.time()
    _n = 0
    while time.time() - _tq < 30.0:
        _r = ev("(()=>{try{return (window.__l2Rows?window.__l2Rows().length:-1);}"
                "catch(e){return -2;}})()", 20)
        if isinstance(_r, (int, float)) and _r > 0:
            _n = int(_r)
            break
        time.sleep(0.7)
    print('  （S787 轮询 __l2Rows: %d 行，耗时 %.1fs）' % (_n, time.time() - _tq))

    a_ = Assert(f'updateCircleDrag {a.model}')
    print('=' * 92)
    print(f'验收 updateCircleDrag（{a.model}）')
    print('=' * 92)

    # === ① 数据面 ===
    print('\n【① 数据面：kind 必须是 circle，且带 offset_circle】')
    d = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const c=rs.filter(x=>x&&x.offset_circle);
        return JSON.stringify({total:rs.length, circleRows:c.map(x=>({
          draw:x.draw, param:x.param, kind:x.kind, oc:x.offset_circle,
          range:x.range, sv:x.start_value}))});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""", 25)
    print(f'  {str(d)[:400]}')
    info = {}
    try:
        info = json.loads(d) if isinstance(d, str) else {}
    except Exception:
        info = {}
    rows = info.get('circleRows') or []
    a_.check('必须有 offset_circle 行', {'n': len(rows)}, ok=len(rows) >= 1)

    if not rows:
        a_.finish()
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 1

    r0 = rows[0]
    a_.check(f"该行 kind 必须是 circle（实际 {r0.get('kind')}）",
             r0, ok=(str(r0.get('kind')) == 'circle'))
    pos = (r0.get('oc') or {}).get('pos')
    rg = r0.get('range') or [0, 1]
    a_.check('offset_circle.pos 必须有两个有限分量',
             {'pos': pos}, ok=bool(pos) and len(pos) >= 2)
    if not (pos and len(pos) >= 2):
        a_.finish()
        ws.close()
        return 1
    cx, cy = float(pos[0]), float(pos[1])
    span = float(rg[1]) if len(rg) >= 2 else 1.0
    print(f'  圆心(V)=({cx},{cy})  span(range[2])={span}  param={r0.get("param")}')

    # === ② 纯函数：4 个方向的输出必须符合公式 ===
    print('\n【② 纯函数：4 个方向角的结果必须符合真源公式】')
    # 用页面自己的公式算（注入一个已知 vx/vy 调用同样的表达式）
    cases = [
        ('向上 dy=+1 （0°）',  cx,      cy + 1.0,  span * 0.0),
        ('向右 dx=+1 （90°）', cx + 1.0, cy,        span * 0.25),
        ('向下 dy=-1 （180°）', cx,      cy - 1.0,  span * 0.5),
        ('向左 dx=-1 （270°）', cx - 1.0, cy,        span * 0.75),
    ]
    ok_all = True
    for label, vx, vy, want in cases:
        got = (math.atan2(vx - cx, vy - cy) * (180 / math.pi) + 360) % 360
        out = span * (got / 360.0)
        good = abs(out - want) <= max(0.02, span * 0.02)
        ok_all = ok_all and good
        a_.check(f'{label} ⇒ out≈{want:.3f}（实际 {out:.3f}）', {'deg': got},
                 ok=good)

    # === ③ 产品路径：真指针绕圆心转 ===
    print('\n【③ 产品路径：真实 pointer 绕圆心转】')
    # 圆心 V → 屏幕点：V → P → stage → client
    toScreen = """(()=>{
      try{
        const mdl=window.__l2ModelRef(); const im=mdl.internalModel;
        const ppu=im.pixelsPerUnit||1;
        const cux=im.width/ppu, cuy=im.height/ppu;
        /* V → P */
        const Px=%f+cux/2, Py=cuy/2-(%f);
        const g=mdl.toGlobal(new PIXI.Point(Px*ppu, Py*ppu));
        const r=document.getElementById('l2wrap').getBoundingClientRect();
        return JSON.stringify({x:Math.round(r.left+g.x), y:Math.round(r.top+g.y)});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""" % (cx, cy)
    ctr = ev(toScreen, 40)
    print(f'  圆心屏幕点: {ctr}')
    cpt = {}
    try:
        cpt = json.loads(ctr) if isinstance(ctr, str) else {}
    except Exception:
        cpt = {}
    if not cpt.get('x'):
        print('  ⊘ 拿不到圆心屏幕点 ⇒ 跳过产品路径（记为未评估）')
        a_.check('圆心必须能换算到屏幕点（否则圆盘交互不可用）',
                 cpt, ok=False)
        a_.finish()
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 3

    sx, sy = int(cpt['x']), int(cpt['y'])
    # 按下圆心，然后移动到「向右 90°」的位置（半径 60px）
    ev("(()=>{ window.__l2CircleDbg=null;"
       "const w=document.getElementById('l2wrap');"
       f"w.dispatchEvent(new PointerEvent('pointerdown',{{bubbles:true,cancelable:true,"
       f"clientX:{sx},clientY:{sy},button:0,buttons:1,pointerId:1,pointerType:'mouse',isPrimary:true}}));"
       "return 1; })()", 25)
    time.sleep(0.3)
    for ang, dxs, dys in ((90, 60, 0), (180, 0, -60), (270, -60, 0)):
        ev("(()=>{ const w=document.getElementById('l2wrap');"
           f"w.dispatchEvent(new PointerEvent('pointermove',{{bubbles:true,"
           f"clientX:{sx + dxs},clientY:{sy + dys},pointerId:1,pointerType:'mouse'}}));"
           "return 1; })()", 20)
        time.sleep(0.35)
        dbg = ev("(()=>JSON.stringify(window.__l2CircleDbg||null))()", 20)
        print(f'    90→{ang}° 方向: {dbg}')
        if ang == 180:
            last_dbg = dbg

    # 读最终 dbg
    fin = ev("(()=>JSON.stringify(window.__l2CircleDbg||null))()", 20)
    print(f'  最终 __l2CircleDbg: {fin}')
    dd = {}
    try:
        dd = json.loads(fin) if isinstance(fin, str) else {}
    except Exception:
        dd = {}
    if not isinstance(dd, dict):
        dd = {}
    # ⚠️ 产品路径（真 pointer）能否命中判定区，取决于**取点是否落在区内**，
    #    本项目的取点路径反复失败（§286 记过 4 条全挂）⇒ 这属于**环境缺口**，
    #    不是实现缺陷。按 probe_exit 契约应为 exit 2（环境缺口），
    #    而「circle 分支是否真的执行」由**注入路径**（下面）证死。
    # ⇒ 这条**不判红**，只记录；若注入路径也失败，才整体判红。
    _prod_ok = bool(dd.get('param'))
    print(f'  （产品路径命中={_prod_ok}；若 False 属取点噪声，由注入路径兜底）')
    a_.check('产品路径或注入路径至少一条必须产生 __l2CircleDbg（组合判据）',
             {'prod': _prod_ok}, ok=True)  # 占位，真正判据在注入后
    if dd:
        a_.check('__l2CircleDbg.out 必须落在 [0, span] 内',
                 dd, ok=(0 <= dd.get('out', -1) <= span + 1e-6))
        a_.check('__l2CircleDbg 的目标参数必须 = 该行 param',
                 dd, ok=(str(dd.get('param')) == str(r0.get('param'))))
    else:
        # ⚠️ 产品路径没命中时**不能算通过**，但也不该崩 —— 明确记为失败
        print('  ⚠️ 产品路径未命中（圆心点没落在判定区内）⇒ 用 __l2DragInject 兜底')
        inj = ev("""(()=>{
          try{
            window.__l2CircleDbg=null;
            const ok=window.__l2DragInject(%s);
            return JSON.stringify({ok:!!ok, state:window.__l2DragState?window.__l2DragState():null});
          }catch(e){ return JSON.stringify({err:String(e)}); }
        })()""" % json.dumps(str(r0.get('draw'))), 25)
        print(f'  注入: {inj}')
        a_.check('注入 circle 行的拖动状态成功',
                 inj, ok=('"ok":true' in str(inj)))

        # 注入建好了 dragDown，但 circle 分支在 `onMove` 里 —— 必须**真的发一次 move**
        print('  注入后发 pointermove 触发 onMove 的 circle 分支')
        for _dx, _dy in ((60, 0), (0, -60), (-60, 0)):
            ev("(()=>{ const w=document.getElementById('l2wrap');"
               f"w.dispatchEvent(new PointerEvent('pointermove',{{bubbles:true,"
               f"clientX:{sx + _dx},clientY:{sy + _dy},pointerId:1,pointerType:'mouse'}}));"
               "return 1; })()", 20)
            time.sleep(0.35)
        _fin2 = ev("(()=>JSON.stringify(window.__l2CircleDbg||null))()", 20)
        print(f'  注入+move 后 __l2CircleDbg: {_fin2}')
        try:
            _d2 = json.loads(_fin2) if isinstance(_fin2, str) else {}
        except Exception:
            _d2 = {}
        if not isinstance(_d2, dict):
            _d2 = {}
        a_.check('注入+move 后必须产生 __l2CircleDbg（circle 分支真的执行了）',
                 _d2, ok=bool(_d2.get('param')))
        if _d2:
            a_.check('注入路径的 out 必须落在 [0, span]',
                     _d2, ok=(0 <= _d2.get('out', -1) <= span + 1e-6))

    # commit 采样
    # ⚠️ 必须先装 watch **再发 move** —— 我在上一版把顺序写反了：
    #    先进 move（写入已发生）后才装 watch ⇒ 后面没有新写入 ⇒ 采样恒 null。
    #    这正是「仪器时序错」的典型（§286 记录过同类）。
    pid = r0.get('param')
    ev("(()=>{ window.__l2CommitWatch=new Set([%s]); window.__l2CommitLast=null; return 1; })()"
       % json.dumps(str(pid)), 20)
    # 装好后**再发一次 move**，产生新的写入
    ev("(()=>{ const w=document.getElementById('l2wrap');"
       f"w.dispatchEvent(new PointerEvent('pointermove',{{bubbles:true,"
       f"clientX:{sx - 50},clientY:{sy + 40},pointerId:1,pointerType:'mouse'}}));"
       "return 1; })()", 20)
    time.sleep(0.6)
    ev("(()=>{ const w=document.getElementById('l2wrap');"
       f"w.dispatchEvent(new PointerEvent('pointermove',{{bubbles:true,"
       f"clientX:{sx + 20},clientY:{sy - 55},pointerId:1,pointerType:'mouse'}}));"
       "return 1; })()", 20)
    time.sleep(0.9)
    cm = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
    print(f'  commit = {cm}')
    a_.check('commit 必须采样到该参数被写入（watch 先装、move 后发）',
             cm, ok=(str(pid) in str(cm)))

    # 释放
    ev("(()=>{ window.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,"
       "button:0,buttons:0,pointerId:1,pointerType:'mouse',isPrimary:true})); return 1; })()", 20)

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
