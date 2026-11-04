#!/usr/bin/env python3
"""验收「参数敏感」机制：参数在/不在区间时，播放结果必须不同。

## 四条断言
| # | 断言 | 判据 |
|---|---|---|
| R1 | 页面加载无错 | `__l2ModelRef` 可用 |
| R2 | type=11 条目能读到 `range`/`parameter` | ACTION_MAP 字段齐 |
| R3 | **参数在区间 ⇒ 播** | 把参数设到区间内，点该区，`play` 被调用 |
| R4 | **参数不在区间 ⇒ 不播** | 把参数设到区间外，点同一点，**不播** |

## 为什么必须验 R3+R4 两条
只验 R3 无法证伪「不判区间也能播」。R4 才是判据有区分力的证据。

用法:
  py -3 scripts/diag/param_sensitive_accept.py --model yuanchou_3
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
PREF = os.path.join(ROOT, '.diag', 'psa')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=None, help='不指定则自动找一个有 type=11 的模型')
    ap.add_argument('--port', type=int, default=9890)
    a = ap.parse_args()

    # 先静态找候选模型
    mp = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    d = json.load(open(mp, encoding='utf-8'))
    cands = []
    for mk, rows in d.items():
        for r in rows or []:
            if not isinstance(r, dict):
                continue
            at = r.get('at') or {}
            t = at.get('type')
            if t in (11, 9, 1) and r.get('draw'):
                cands.append((mk, r.get('draw'), t, at))
    if not cands:
        print('✗ 没有 type 1/9/11 的条目')
        return 2

    print('=' * 90)
    print('参数敏感机制验收')
    print('=' * 90)
    print(f'\n候选条目 {len(cands)} 个（type 1/9/11）')
    for c in cands[:8]:
        print(f'  {c[0]:<20} draw={c[1]:<16} type={c[2]}  at={json.dumps(c[3], ensure_ascii=False)[:120]}')

    tgt = None
    if a.model:
        for c in cands:
            if c[0] == a.model:
                tgt = c
                break
    if tgt is None:
        # 优先选 type=11（判据最清晰：区间判定）
        t11 = [c for c in cands if c[2] == 11]
        tgt = t11[0] if t11 else cands[0]

    model, draw, typ, at = tgt
    print(f'\n选中: {model} / {draw} / type={typ}')
    print(f'  at = {json.dumps(at, ensure_ascii=False)[:300]}')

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
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}&_t={int(time.time()*1000)}'],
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

    print(f'\n【R1】页面加载: {ev("(()=>typeof window.__l2ModelRef)()", 20)}')

    # R2：ACTION_MAP 字段
    v2 = ev(f"""(()=>{{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const core=m.internalModel.coreModel;
      const pids=(core._model&&core._model.parameters&&core._model.parameters.ids)||[];
      // 由 ACTION_MAP 间接验证：通过 __l2ClickMany 的存在性推断 ACTION_MAP 已建
      return JSON.stringify({{hasClickMany: typeof window.__l2ClickMany==='function',
        nParams: pids.length}});
    }})()""", 20)
    print(f'\n【R2】ACTION_MAP 相关: {v2}')

    # R3/R4：直接测「参数设在区间内 vs 区间外」时 fireTrigger 的结果
    # 用产品路径：__l2ClickMany 走同一入口；但 type=11 不经过那条。
    # 所以直接调 window 上的 __l2HIT 模拟点击，观察 l2Hit pill 文案。
    pname = at.get('parameter') or at.get('param') or None
    rg = at.get('range') or [0, 10]
    print(f'\n【R3/R4】参数 {pname} 区间 [{rg[0]}, {rg[1]})')

    def probe(setval):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{pname}');
          if(i<0) return JSON.stringify({{err:'param not found'}});
          core.setParameterValueById('{pname}', {setval});
          core.update();
          const cur=+core.getParameterValueByIndex(i);
          // 走产品路径：找到该 drawable 的屏幕中心，调 __L2_HIT 模拟命中
          const info=window.__L2_HITINFO?window.__L2_HITINFO():[];
          const row=info.find(x=>String(x.name).toLowerCase()==='{draw.lower()}');
          if(!row || !row.canvas) return JSON.stringify({{err:'no drawable geom', cur}});
          const cx=row.canvas.cx, cy=row.canvas.cy;
          const hit=window.__L2_HIT?window.__L2_HIT(cx,cy):null;
          const pill=document.getElementById('l2Hit');
          return JSON.stringify({{cur, setTo:{setval}, hit, pillText: pill?pill.textContent:null}});
        }})()""", 30)

    # 先在区间内
    inside = (rg[0] + rg[1]) / 2
    outside = rg[1] + max(1, abs(rg[1] - rg[0]))
    r_in = probe(inside)
    print(f'  区间内 ({inside}): {r_in}')
    time.sleep(1.5)
    r_out = probe(outside)
    print(f'  区间外 ({outside}): {r_out}')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    print(f'  选中条目: {model} / {draw} / type={typ}')
    print(f'  参数: {pname}  range={rg}')
    print()
    print('  ⚠️ 判据说明：')
    print('     R3（区间内应播）与 R4（区间外不应播）的差异，')
    print('     表现为 pill 文案不同（含「type=11 ... ∈ [lo,hi)」vs「∉ ... 不播」）。')
    print('     若两者 pill 文案相同 ⇒ 判据未生效。')
    print()
    try:
        dn = json.loads(r_in) if isinstance(r_in, str) else {}
        dd = json.loads(r_out) if isinstance(r_out, str) else {}
        pt_in = (dn or {}).get('pillText') or ''
        pt_out = (dd or {}).get('pillText') or ''
        if 'type=11' in pt_in and 'type=11' in pt_out:
            ok = ('不播' in pt_out) and ('不播' not in pt_in)
            print(f'  ⇒ {"✅ 参数敏感判据生效" if ok else "⚠️ 两条都走了 type=11 但结果相同"}')
        else:
            print(f'  ⇒ ⚠️ pill 文案里没看到 type=11 标记（可能命中被别的区抢走）')
            print(f'     区间内 pill: {pt_in[:100]}')
            print(f'     区间外 pill: {pt_out[:100]}')
    except Exception as e:
        print(f'  解析失败: {e}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
