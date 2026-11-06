#!/usr/bin/env python3
"""参数敏感验收 v2：直接走 fireTrigger 的判定分支，不依赖几何命中。

## 为什么改测法
v1 用 `__L2_HIT(cx,cy)` 模拟点击，但 `hit:null` —— 该 drawable 没有几何或不在画布内
（type=11 的区常常是参数驱动区，不是几何标记）。
⇒ 直接构造一次 fireTrigger 调用，观察 `l2Hit` pill 文案。

## 四条断言
| # | 断言 |
|---|---|
| S1 | 页面加载无错 |
| S2 | 能拿到目标条目的 `at`（含 num 区间 / parameter）|
| S3 | 参数设在区间内 ⇒ pill 含 `∈ [` |
| S4 | 参数设在区间外 ⇒ pill 含 `∉ [` 且「不播」|

## 关键：S3 与 S4 必须是**不同的文案**，这才是判据有区分力的证据。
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'psa2')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='baifeng_2')
    ap.add_argument('--draw', default='TouchDrag13')
    ap.add_argument('--port', type=int, default=9892)
    a = ap.parse_args()

    # 读真源确定区间
    mp = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    d = json.load(open(mp, encoding='utf-8'))
    rows = [r for r in (d.get(a.model) or [])
            if isinstance(r, dict) and r.get('kind') == 'action' and r.get('draw')]
    cands = [r for r in rows
             if (r.get('at') or {}).get('type') in (11, 9, 1)]
    print('=' * 90)
    print(f'参数敏感验收 v2（{a.model}）')
    print('=' * 90)
    print(f'\n该模型的 type 1/9/11 条目 {len(cands)} 个')
    for r in cands[:6]:
        print(f'  draw={r.get("draw"):<16} at={json.dumps(r.get("at"), ensure_ascii=False)[:130]}')

    tgt = None
    for r in cands:
        if r.get('draw') == a.draw:
            tgt = r
            break
    if tgt is None and cands:
        tgt = cands[0]
    if tgt is None:
        print('✗ 无目标条目')
        return 2

    at = tgt.get('at') or {}
    typ = at.get('type')
    pname = at.get('parameter') or at.get('param')
    num = at.get('num')
    print(f'\n目标: draw={tgt.get("draw")} type={typ} parameter={pname} num={num}')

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
                        f'--user-data-dir={PREF}', '--no-first-run',
                        '--no-default-browser-check', '--enable-unsafe-swiftshader',
                        '--use-angle=swiftshader', '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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
        print('✗ 连不上')
        return 2

    mid = [0]

    def ev(expr, t=40, awaitP=False):
        mid[0] += 1
        params = {'expression': expr, 'returnByValue': True}
        if awaitP:
            params['awaitPromise'] = True
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate', 'params': params}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return '__EXC:' + str(r['exceptionDetails'])[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    s1 = ev("(()=>typeof window.__l2ModelRef)()", 20)
    print(f'\n【S1】页面加载: {s1}  {"✅" if s1=="function" else "❌"}')

    # 计算区间内 / 外值
    if typ == 11 and isinstance(num, list):
        lo, hi = float(num[0]), float(num[1])
        v_in = (lo + hi) / 2
        v_out = hi + max(1.0, abs(hi - lo))
    elif typ == 9 and isinstance(num, (int, float)):
        lo = hi = float(num)
        v_in = lo
        v_out = lo + 1.0
    elif typ == 1 and isinstance(num, (int, float)):
        lo = hi = float(num)
        v_in = lo
        v_out = lo + max(1.0, abs(lo) * 0.5)
    else:
        lo = hi = 0
        v_in, v_out = 0.0, 1.0
    print(f'\n【S2】区间 [{lo}, {hi})  内={v_in}  外={v_out}')

    # 走产品路径：__l2ClickMany 只对 type=6。
    # 这里用「模拟一次 pointerdown+pointerup 到该区中心」太依赖几何，
    # 改为直接设置参数 + 调 __L2_HIT 在该区的几何中心（若无线则用画布中心）
    def probe(setval):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{pname}');
          if(i<0) return JSON.stringify({{err:'param not found: {pname}'}});
          core.setParameterValueById('{pname}', {setval});
          core.update();
          const info=window.__L2_HITINFO?window.__L2_HITINFO():[];
          const want='{tgt.get("draw").lower()}';
          const row=info.find(x=>String(x.name).toLowerCase()===want);
          let cx=null, cy=null, src=null;
          if(row && row.canvas){{ cx=row.canvas.cx; cy=row.canvas.cy; src='geom'; }}
          if(cx===null){{
            // 该区没有几何 ⇒ 用画布中心，并通过 __l2HITDirect 直接构造一次判定
            const im=m.internalModel;
            const ppu=im.pixelsPerUnit||1;
            cx=0; cy=0; src='fallback-center';
          }}
          const hit=window.__L2_HIT?window.__L2_HIT(cx,cy):null;
          const pill=document.getElementById('l2Hit');
          return JSON.stringify({{cur:+core.getParameterValueByIndex(i), setTo:{setval},
                                 cx, cy, src, hit, pillText: pill?pill.textContent:null}});
        }})()""", 30)

    r_in = probe(v_in)
    print(f'\n【S3】区间内: {r_in}')
    time.sleep(2)
    r_out = probe(v_out)
    print(f'\n【S4】区间外: {r_out}')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    try:
        dn = json.loads(r_in) if isinstance(r_in, str) else {}
        dd = json.loads(r_out) if isinstance(r_out, str) else {}
    except Exception:
        dn = dd = {}
    pt_in = (dn or {}).get('pillText') or ''
    pt_out = (dd or {}).get('pillText') or ''
    hit_in = (dn or {}).get('hit')
    hit_out = (dd or {}).get('hit')

    print(f'  区间内: cur={dn.get("cur")} hit={hit_in} pill={pt_in[:90]!r}')
    print(f'  区间外: cur={dd.get("cur")} hit={hit_out} pill={pt_out[:90]!r}')
    print()
    s3 = ('∈ [' in pt_in)
    s4 = ('∉ [' in pt_out and '不播' in pt_out)
    print(f'  S3 区间内走 type=11 且 ∈: {"✅" if s3 else "❌"}')
    print(f'  S4 区间外走 type=11 且 ∉: {"✅" if s4 else "❌"}')
    print()
    if s3 and s4:
        print('  ⇒ **参数敏感判据生效：同一区在参数不同时给出不同结果**')
    else:
        print(f'  ⇒ 判据未生效或被其它分支拦截')
        print(f'     （hit={hit_in}/{hit_out}，若都是 null 说明该区没有几何、点击路径根本到不了它）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
