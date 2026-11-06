#!/usr/bin/env python3
"""验收 §290：`_truthStateFor` 修复（去掉 `!e.param` 前置）。

## 判据
```
① `type=7` 且 `param=NULL` 的 30 行，其 `state_sets` 现在应能被查询到
② 阳性：按该行 state_sets 的键查 ⇒ 返回该值
③ 阴性对照：按绝不存在的键查 ⇒ 返回 null（不误报）
④ 回归：`param` 非空的普通行行为不变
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
PREF = os.path.join(ROOT, '.diag', 'statefix')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='suweiaitongmeng_3')
    ap.add_argument('--port', type=int, default=10276)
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

    print('=' * 88)
    print(f'验收 _truthStateFor 修复（{a.model}）')
    print('=' * 88)

    print('\n【① 数据面：param=NULL 但带 state_sets 的行】')
    d = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const noParam=rs.filter(x=>x&&x.state_sets&&!x.param);
        return JSON.stringify({total:rs.length,
          noParamWithSS: noParam.length,
          sample: noParam.slice(0,3).map(x=>({type:x.type, action:x.action,
            ss:x.state_sets, st:x.state_type}))});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {str(d)[:400]}')
    try:
        info = json.loads(d) if isinstance(d, str) else {}
    except Exception:
        info = {}

    # 取一条用来测
    key = None
    smp = info.get('sample') or []
    if smp and smp[0].get('ss'):
        ss = smp[0]['ss']
        key = list(ss.keys())[0] if ss else None
    print(f'  用于测试的 state_sets 键: {key}')

    if not key:
        print('  ✗ 无可用样本')
        ws.close()
        return 3

    print('\n【② 阳性：`_truthStateFor(key)` 应返回非 null 且含该值】')
    r1 = ev("(()=>{ try{ const v=window.__l2TruthFor? window.__l2TruthFor(%s):null;"
           "return JSON.stringify(v); }catch(e){ return 'ERR:'+e; } })()"
           % json.dumps(str(key)), 25)
    print(f'  {str(r1)[:300]}')

    print('\n【③ 阴性对照：绝不存在的键】')
    r2 = ev("(()=>{ try{ const v=window.__l2TruthFor? window.__l2TruthFor('__zzz_nope__'):null;"
           "return JSON.stringify(v); }catch(e){ return 'ERR:'+e; } })()", 25)
    print(f'  {str(r2)[:200]}')

    print('\n【④ 回归：param 非空的行仍能查到】')
    r3 = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.param&&x.state_sets);
        if(!h) return 'no-normal-row';
        const k=Object.keys(h.state_sets)[0];
        const v=window.__l2TruthFor? window.__l2TruthFor(k):null;
        return JSON.stringify({key:k, got:v});
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    print(f'  {str(r3)[:300]}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('''  · ① noParamWithSS 应 = 30（type=7 带 state_sets 的行数）
  · ② 阳性应返回对象（非 null），说明 param 为空的行现在也能表态
  · ③ 阴性应返回 null（不误报）
  · ④ 回归：普通行行为不变''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
