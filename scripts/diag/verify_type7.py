#!/usr/bin/env python3
"""验收 `type=7`（`DRAG_LISTENER_EVENT`）执行层。

## 判据
```
① 数据面：`listener_data` 已导出（全库 60 行，type=7 的 31 行全带）
② 纯函数：`__l2ListenerApply(7, ctx)` 在 ctx 命中时返回 true 且 `__l2ListenerApplied` 递增
③ 写入面：命中后该参数被 `paramExec` 写进（commit 采样能读到）
④ 阴性对照：ctx 不命中时不应写（返回 false，计数不变）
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
PREF = os.path.join(ROOT, '.diag', 'type7')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_type7'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10262)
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
    print(f'验收 type=7 DRAG_LISTENER_EVENT（{a.model}）')
    print('=' * 92)

    print('\n【① 数据面：listener_data 已导出】')
    d = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const ld=rs.filter(x=>x&&x.listener_data);
        const t7=rs.filter(x=>x&&x.type===7);
        return JSON.stringify({total:rs.length, withLD:ld.length, type7:t7.length,
          sample: ld.slice(0,3).map(x=>({p:x.param, type:x.type, ld:x.listener_data}),
          )});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {str(d)[:400]}')

    print('\n【② 纯函数：用真实 listener_data 造一个命中 ctx】')
    # 取一条 listener_data 的 change 第一个名字，用它当 ctx 的 draw
    probe = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.listener_data&&x.listener_data.change&&x.param);
        if(!h) return null;
        const c=h.listener_data.change[0];
        const nm=(c&&c[1]&&c[1][0])? String(c[1][0]) : null;
        return JSON.stringify({param:h.param, ldType:h.listener_data.type,
          first:nm, mode:c[0], val:c[2]});
      }catch(e){ return null; }
    })()""", 25)
    print(f'  目标行: {probe}')
    try:
        t = json.loads(probe) if isinstance(probe, str) else {}
    except Exception:
        t = {}
    pid, nm, ldtype = t.get('param'), t.get('first'), t.get('ldType')
    print(f'  param={pid}  匹配名={nm}  listenerType={ldtype}')

    if pid and nm:
        print('\n【②-a 阳性：ctx.draw = 匹配名】')
        ev("(()=>{ window.__l2ListenerApplied=0; return 1; })()", 20)
        r1 = ev("""(()=>{
          try{
            const ok=window.__l2ListenerApply(2, {draw:%s, actionName:%s, idle:null, param:%s});
            return JSON.stringify({ok, applied:window.__l2ListenerApplied||0});
          }catch(e){ return 'ERR:'+e; }
        })()""" % (json.dumps(str(nm)), json.dumps(str(nm)), json.dumps(str(pid))), 25)
        print(f'  {r1}')

        print('\n【②-b 阴性对照：ctx.draw = 绝不会命中的名字】')
        r2 = ev("""(()=>{
          try{
            window.__l2ListenerApplied=0;
            const ok=window.__l2ListenerApply(%s, {draw:__NOPE__, actionName:__NOPE__, idle:null, param:null});
            return JSON.stringify({ok, applied:window.__l2ListenerApplied||0});
          }catch(e){ return 'ERR:'+e; }
        })()""".replace('__NOPE__', json.dumps('__no_such_name_zzz__')), 25)
        print(f'  {r2}')

    print('\n【③ 写入面：commit 采样该参数】')
    if pid:
        ev("(()=>{ window.__l2CommitWatch=new Set([%s]); window.__l2CommitLast=null; return 1; })()"
           % json.dumps(pid), 20)
        time.sleep(0.8)
        cm = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
        print(f'  commit 采样: {cm}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ① withLD 应 = 60（全库 listener_data 非空行数），type7 应 = 31
  · ②-a ok=true 且 applied>0      ← 命中并写入
  · ②-b ok=false 且 applied=0     ← **阴性对照必须有区分力**（不命中的不能写）
  · ③ commit 应读到该参数的值（说明真进了 paramExec）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
