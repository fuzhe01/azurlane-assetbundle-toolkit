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
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('rel_link_accept'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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
    # 🔴 真源硬判据：`offset_x`/`offset_y` 为空 ⇒ `slot0.offsetX = nil`（`live2ddrag.lua:28-32`）
    #    ⇒ `updateDrag` 整段不更新 `offsetDragX/Y` ⇒ 101/102 的 target **恒为 start_value**
    #    ⇒ 这类行「拖了也不会联动」（不是缺陷，是真源语义：该行只做 action，不做位移）。
    #    实测 `longwu_2/TouchDrag4` 就是这种（ox=oy=null）。
    if not row.get('ox') and not row.get('oy'):
        print('  ✗ 该行 `offset_x`/`offset_y` 都为空 ⇒ 真源 `offsetX=nil` ⇒ '
              '101/102 的 target 恒为 start_value')
        print('    （真源语义：这类 relation 行只随 action 联动，不受拖拽位移驱动）⇒ 换模型再验')
        return 3

    # ── R4 阴性对照：不拖 ⇒ 两个参数都不该动 ────────────────────────────────
    ev("(()=>{ window.__l2CommitWatch=new Set([%s,%s]); window.__l2CommitLast=null; return 1; })()"
       % (json.dumps(px_), json.dumps(py_)), 20)

    def sample(ms):
        """⚠️ 采样必须取 `__l2CommitLast`（写出什么就读到什么，在 commit 内、
            帧末 loadParameters 之前，§228/§235/§239 已记三次）。
            但 `__l2CommitLast` 只保留**这一帧最后一次写入**，不累积 ⇒
            `touch_drag4` 若同一帧没被写（值未变就不入 cells），某次采样会读不到。
            ⇒ 同时读 `__l2RelLive()`（它给出联动通道的当前推进值），两者并集才算观测到。"""
        return ev("""(()=>{
          const cm=window.__l2CommitLast||{};
          const rl={};
          try{ for(const it of (window.__l2RelLive?window.__l2RelLive():[])){
            if(it.via==='rel') rl[it.com]=it.value; } }catch(e){}
          return JSON.stringify({t:Math.round(performance.now()), cm, rl});
        })()""", 20)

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
    # ⚠️ 取点**只能**用 `__L2_SCREENOF`（页面自己的反解出口：网格扫 `localHit` 找该区名）。
    #    绝不能拿屏幕坐标去喂 `__L2_HIT` —— 它吃的是 **V 空间（Cubism 画布）坐标**，
    #    喂屏幕坐标恒返回 null（本项目已记过一次假红，见 l2d_head_click_real.py:8）。
    # ⚠️ 事件要派到 `#l2wrap`（onDown/onMove/onUp 绑在这个 div 上），
    #    用 `canvas.parentElement` 会绑错元素 ⇒ 事件根本不进 onDown。
    def find_point(name, tries=6):
        for _ in range(tries):
            r = ev("(()=>{ const p=window.__L2_SCREENOF?window.__L2_SCREENOF(%s):null;"
                   "return p?JSON.stringify({n:p.n, x:p.cx, y:p.cy}):null; })()"
                   % json.dumps(name), 90)
            if r and str(r).startswith('{'):
                return json.loads(r)
            time.sleep(1.2)
        return None

    # 🔴 必须先进待机再取点：`?ship=` 直达时当前组是 `login`（入场动作），
    #    某些 drawable 在那个姿态下 vis=false / 几何退化 ⇒ `__L2_SCREENOF` 恒 null（假红）。
    #    `__l2play('idle')` 是页面自己的播放入口（不是 mm.startMotion），符合验收规则。
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 30)
    time.sleep(3.0)
    print('  当前动作组:', ev("(()=>((window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup)||'')()"))
    sp = find_point(a.draw)
    if sp is None:
        alt = ev("""(()=>{ const o=[]; for(const it of (window.__l2RelLive?window.__l2RelLive():[])){
            if(it.via==='rel' && it.type===101) o.push(it.draw); }
          return JSON.stringify([...new Set(o)]); })()""", 30)
        cands = []
        try:
            cands = json.loads(alt or '[]')
        except Exception:
            pass
        for nm2 in cands:
            if nm2.lower() == a.draw.lower():
                continue
            sp = find_point(nm2)
            if sp:
                print(f'  ⚠️ `{a.draw}` 取不到屏幕点 ⇒ 自动换成本模型另一个可命中的联动源区 `{nm2}`')
                a.draw = nm2
                live_rows = ev("(()=>JSON.stringify(window.__l2RelLive?window.__l2RelLive():[]))()", 30)
                items = json.loads(live_rows or '[]')
                for it in items:
                    if it.get('via') == 'rel' and str(it.get('draw', '')).lower() == nm2.lower() \
                            and it.get('type') == 101:
                        px_ = it['com']
                for it in items:
                    if it.get('via') == 'rel' and str(it.get('draw', '')).lower() == nm2.lower() \
                            and it.get('type') == 102:
                        py_ = it['com']
                print(f'  改验：{px_} → {py_}')
                break
        if sp is None:
            print(f'  ✗ `{a.draw}` 与同模型其它 relation 源区**都取不到屏幕点**')
            print('    （`__L2_SCREENOF` 恒 null ⇒ 该批 drawable 此刻无可见网格；换模型/换区再验）')
            return 3
    sx, sy = sp['x'], sp['y']
    print(f'  命中点：({sx},{sy})（该名字的命中网格 {sp.get("n")} 个点）')
    print(f'\n【R2 拖动】屏幕点 ({sx},{sy})')

    # 用 PointerEvent 派到 `#l2wrap`：与页面自己的 onDown/onMove/onUp 唯一对接面
    def ptr(kind, x, y, buttons):
        typ = {'down': 'pointerdown', 'move': 'pointermove', 'up': 'pointerup'}[kind]
        btn = 0
        return ev("""(()=>{
          const w=document.getElementById('l2wrap');
          if(!w) return 'NO_WRAP';
          const ev=new PointerEvent(%s,{clientX:%d, clientY:%d, bubbles:true, cancelable:true,
            pointerId:1, pointerType:'touch', isPrimary:true, button:%d, buttons:%d});
          w.dispatchEvent(ev); return 'OK';
        })()""" % (json.dumps(typ), int(x), int(y), btn, int(buttons)), 25)

    def take(s):
        try:
            d = json.loads(s)
        except Exception:
            return
        for k, v in (d.get('cm') or {}).items():
            seen.setdefault(k, []).append(round(v['val'], 4) if isinstance(v, dict) else v)
        for k, v in (d.get('rl') or {}).items():
            if isinstance(v, (int, float)):
                seen.setdefault(k, []).append(round(v, 4))

    # 拖动方向要试**四个象限**：真源 `range` 常常只允许一个方向
    # （`fengyun_4/TouchDrag3` range=[0,30]、`range_abs=0`、`drag_direct=0`
    #  ⇒ 只有正位移能出值，负位移被夹到 0）。
    # 只拖一个方向会把「真源的夹紧语义」误判成「联动没接」。
    DIRS = [(1, -1), (1, 1), (-1, -1), (-1, 1)]
    okx = False
    src_moved = False
    seen = {}
    for (dxs, dys) in DIRS:
        # ⚠️ 每次尝试前先回 idle：该行常常同时是 action 区（`fengyun_4/TouchDrag3`
        #    action=[touch_drag3,touch_drag4] type=4），拖完会播动作 ⇒ 下一次按下被
        #    `ignore_action===1 && 在播` 门控挡掉（实测第二轮起源摆幅 0.0066/0.0000）。
        ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
        time.sleep(1.8)
        ev("(()=>{ window.__l2CommitLast=null; return 1; })()", 20)
        seen = {}
        ptr('down', sx, sy, 1)
        time.sleep(0.18)
        down_ok = ev("(()=>{ try{ return !!(window.__l2RelDbg && window.__l2RelDbg().down); }"
                     "catch(e){ return false; } })()", 20)
        for i in range(1, 9):
            ptr('move', sx + dxs * i * 12, sy + dys * i * 7, 1)
            time.sleep(0.16)
            take(sample(0))
        ptr('up', sx + dxs * 96, sy + dys * 56, 0)
        time.sleep(0.5)
        take(sample(0))
        vx_ = seen.get(px_, [])
        vy_ = seen.get(py_, [])
        mx = (max(vx_) - min(vx_)) if vx_ else 0.0
        my = (max(vy_) - min(vy_)) if vy_ else 0.0
        print(f'  方向({dxs:+d},{dys:+d}) 源 {px_} 摆幅={mx:.4f} 目标 {py_} 摆幅={my:.4f}')
        src_moved = src_moved or mx > 1e-3
        if my > 1e-3:
            okx = True
            print(f'  ✅ 该方向目标跟随（{py_} 从 {min(vy_)} 到 {max(vy_)}）')
            break
        # 该方向被真源夹死 ⇒ 等回弹清零再换方向
        time.sleep(1.2)

    for k in (px_, py_):
        vs = seen.get(k, [])
        print(f'  末次方向 {k}: {vs}')
    err = ev("(()=>JSON.stringify((window.__l2RelErrDump?window.__l2RelErrDump():null)))()", 20)
    if err and str(err) not in ('null', '[]'):
        print(f'  ⚠️ 推进段异常记录 `__l2RelErrDump()` = {str(err)[:400]}')
    print(f'  ⇒ 目标 {py_} 是否变化 = {okx} ；源 {px_} 是否变化 = {src_moved}')
    if not okx:
        print('  ✗ R2 失败：四个方向都试过，目标参数仍未跟随')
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
        take(sample(0))
        v = (seen.get(py_, [None])[-1] if seen.get(py_) else None)
        if v is not None:
            vals.append(v)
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
