#!/usr/bin/env python3
"""核实 T1 是否因「COSTUME_FOLLOW 已清空」而复发。

## 背景（这里有矛盾）
```
c3212bb  T1 定案：不复现。归因「是今天 §200 那次修复的效果」
         §200 的修复 = COSTUME_FOLLOW{'ougen_8': {Param500: Stock2}}
2026-11-04  该配置被否证并删除（Param500 实测只压手掌印，不是丝袜开关）
            ⇒ **支撑 T1「已解决」的机制被删掉了**
```
⇒ 必须实测：当前版本播 `touch_drag1` 时，穿 vs 脱丝袜画面是否不同。

## 判据（复刻 c3212bb 的方法）
1. 只在**动作活跃帧**采样（不是任意帧）
2. 先确认 **设值真的生效**（Stock2 两组不同）
3. 比较两组画面；差异 > 阈值 ⇒ 不复现（好）；≈0 ⇒ 复发（坏）

## 为什么不能只看代码
`Param500` 到底影响什么，前一轮的两次测量结论相反（一次说隐藏丝袜件、一次说只压手掌印）。
⇒ 只能实测。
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
PREF = os.path.join(ROOT, '.diag', 't1chk')

# 复刻 c3212bb 观察到的 4 个随丝袜状态变化的 drawable
WATCH = {'d733': '全丝袜', 'd735': '无丝袜', 'd461': '右腿', 'd609': '裸足'}


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t1_regression_check'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--act', default='touch_drag1')
    ap.add_argument('--port', type=int, default=9952)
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
                        '--window-size=1400,950',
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

    def ev(expr, t=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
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

    print('=' * 90)
    print(f'T1 复核：{a.model} / {a.act}  穿 vs 脱丝袜')
    print('=' * 90)

    # ① 确认 COSTUME_FOLLOW 是否为空
    cur = ev("(()=>{ try{ return JSON.stringify(window.__l2CostumeFollowDbg?window.__l2CostumeFollowDbg():'(无出口)'); }catch(e){ return ''+e; } })()", 20)
    print(f'\n  COSTUME_FOLLOW 出口: {cur}')

    def sample(stock2):
        """设 Stock2 → 播动作 → 在活跃帧读 4 个 drawable 的 opacity"""
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef(); const im=m.internalModel; const core=im.coreModel;
          // ① 设 Stock2 并确认生效
          const si=core.getParameterIndex('Stock2');
          if(si<0) return JSON.stringify({{err:'no Stock2'}});
          core.setParameterValueById('Stock2', {stock2});
          const stock2Now=+core.getParameterValueByIndex(si);

          // ② 播动作（走产品的 play）
          try{{ window.__l2play('{a.act}'); }}catch(e){{}}

          // ③ 立即在活跃帧采样（不等待帧循环覆盖）
          const out={{}}
          for(const nm of ['d733','d735','d461','d609']){{
            try{{
              const di=core.getDrawableIndex(nm);
              out[nm]= di>=0 ? (core.getDrawableDynamicFlagIsVisible(di)?1:0) : null;
            }}catch(e){{ out[nm]='ERR'; }}
          }}
          return JSON.stringify({{stock2:{stock2}, stock2Now, vis:out}});
        }})()""", 30)

    print(f'\n【A】Stock2=0（脱/无丝袜）')
    r0 = sample(0)
    print(f'  {r0}')
    time.sleep(2)

    print(f'\n【B】Stock2=1（穿丝袜）')
    r1 = sample(1)
    print(f'  {r1}')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)

    def pk(s):
        try:
            return json.loads(s) if isinstance(s, str) else {}
        except Exception:
            return {}
    d0, d1 = pk(r0), pk(r1)
    print(f'  A: Stock2 设 0 → 读回 {d0.get("stock2Now")}  可见性 {d0.get("vis")}')
    print(f'  B: Stock2 设 1 → 读回 {d1.get("stock2Now")}  可见性 {d1.get("vis")}')
    print()

    v0, v1 = d0.get('vis') or {}, d1.get('vis') or {}
    ok_set = (d0.get('stock2Now') == 0 and d1.get('stock2Now') == 1)
    print(f'  ① 设值生效（Stock2 两组不同）: {"✅" if ok_set else "❌ 仪器问题"}')
    diffs = {k: (v0.get(k), v1.get(k)) for k in WATCH
             if v0.get(k) is not None and v1.get(k) is not None and v0.get(k) != v1.get(k)}
    print(f'  ② 两组可见性不同的件: {diffs if diffs else "（无）"}')
    print()
    if not ok_set:
        print('  ⇒ 仪器问题，结论不可信')
    elif diffs:
        print(f'  ⇒ **两组画面不同 ⇒ T1 不复现**（{len(diffs)} 件随丝袜状态变化）')
    else:
        print('  ⇒ **两组完全相同 ⇒ T1 可能已复发**（COSTUME_FOLLOW 被清空后失去联动）')
        print('     但注意：本探针只看了 4 件可见性，需补像素级差分才能定案')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
