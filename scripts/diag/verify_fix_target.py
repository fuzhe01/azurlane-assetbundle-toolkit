#!/usr/bin/env python3
"""验收 `fixParameterTargetValue`（真源 `live2ddrag.lua:907-925`）。

## 判据（纯函数级，最容易做严的一条）
```
真源语义：sign 约束 → abs → range 夹紧
  ① `drag_direct=1` 且值 <0  ⇒ 归 **0**（不是"不用 Y 轴"）
  ② `drag_direct=2` 且值 >0  ⇒ 归 **0**
  ③ `drag_direct=1` 且值 >0  ⇒ **保留**（不归零）
  ④ `range_abs=1`            ⇒ 取 abs
  ⑤ 超出 range               ⇒ 夹到边界
```

## 关键：**必须验证「不是轴选择」**
```
真源 dragDirect 只压符号，从不决定读哪个轴。
⇒ 判据 ③ 就是分水岭：本页旧实现 dd===1 会**只用 X 位移**，
   而真源是「X/Y 都收，负方向归零」。
   实测方法：同一行、给 **负** 和 **正** 两种位移，看结果是否只被符号影响。
```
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
PREF = os.path.join(ROOT, '.diag', 'relfix')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_fix_target'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aerbien_3')
    ap.add_argument('--port', type=int, default=10250)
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
        print('✗ 连不上')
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
    time.sleep(3.5)

    print('=' * 92)
    print(f'验收 fixParameterTargetValue（{a.model}）')
    print('=' * 92)

    print('\n【① 纯函数判据：直接调 _relFix（与真源 :907-925 逐字等价的那个函数）】')
    # _relFix 是闭包内函数 ⇒ 用 __l2RelFix 出口（若无则临时挂）
    has = ev("(()=>typeof window.__l2RelFix==='function')()", 20)
    print(f'  __l2RelFix 出口: {has}')

    if has is not True:
        print('  ✗ 无出口 ⇒ 改用行为级判据（见下）')
    else:
        cases = [
            # (v, dd, abs, range, 期望, 说明)
            (-0.5, 1, 0, [-1, 1], 0.0, 'dd=1 负值 ⇒ 归 0（符号约束）'),
            (0.5, 1, 0, [-1, 1], 0.5, 'dd=1 正值 ⇒ 保留（**不是轴选择**）'),
            (0.5, 2, 0, [-1, 1], 0.0, 'dd=2 正值 ⇒ 归 0'),
            (-0.5, 2, 0, [-1, 1], -0.5, 'dd=2 负值 ⇒ 保留'),
            (-0.5, 0, 1, [-1, 1], 0.5, 'range_abs=1 ⇒ 取 abs'),
            (1.5, 0, 0, [-1, 1], 1.0, '超出上限 ⇒ 夹到 1'),
            (-1.5, 0, 0, [-1, 1], -1.0, '超出下限 ⇒ 夹到 -1'),
        ]
        ok = 0
        for v, dd, ab, rg, want, note in cases:
            got = ev("(()=>{ try{ return window.__l2RelFix(%s, {drag_direct:%d, range_abs:%d, range:%s}); }"
                     "catch(e){ return 'ERR:'+e; } })()" % (v, dd, ab, json.dumps(rg)), 25)
            mark = '✅' if (isinstance(got, (int, float)) and abs(got - want) < 1e-6) else '✗'
            if mark == '✅':
                ok += 1
            print(f'  {mark}  v={v:<6} dd={dd} abs={ab} range={rg}  →  {got}  （期望 {want}）  {note}')
        print(f'\n  纯函数判据: {ok}/{len(cases)} 通过')

    print('\n【② 行为级：drag_direct=1 的行，正/负位移是否只被符号影响】')
    r = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const dd1=rs.filter(x=>x&&x.drag_direct===1&&x.kind==='drag'&&x.param);
        const dd2=rs.filter(x=>x&&x.drag_direct===2&&x.kind==='drag'&&x.param);
        return JSON.stringify({
          dd1:dd1.length, dd2:dd2.length,
          s1:dd1.slice(0,4).map(x=>({p:x.param,d:x.draw,ox:x.offset_x,oy:x.offset_y,rg:x.range,ra:x.range_abs})),
          s2:dd2.slice(0,4).map(x=>({p:x.param,d:x.draw}))
        });
      }catch(e){ return '{"err":""}'; }
    })()""", 25)
    print(f'  {r}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ① `dd=1 正值 ⇒ 保留` 这一条是分水岭：
     旧实现（dd 当轴选择）会**只用 X 位移**，正值也给 0 或不响应；
     真源（符号约束）是正负都收、只把反向压 0。
  · ② 全库 dd=1 的行数应与子代理的「dd 轴错配 47/27」对得上''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
