#!/usr/bin/env python3
"""直接调试 `_listenerApplyFor`：打印每一步的中间量。"""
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
PREF = os.path.join(ROOT, '.diag', 'lddbg')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='suweiaitongmeng_3')
    ap.add_argument('--port', type=int, default=10280)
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
                    return '__EXC:' + str(det.get('description') or '')[:300]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 88)
    print('调试 _listenerApplyFor')
    print('=' * 88)

    # 逐行打印 listener_data 与 state_sets
    print('\n【该模型所有 listener_data 行】')
    d = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const out=[];
        for(const x of rs){
          if(!x||!x.listener_data) continue;
          out.push({param:x.param, action:x.action, type:x.type,
            ldType:x.listener_data.type,
            change:x.listener_data.change,
            hasSS: !!x.state_sets});
        }
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {str(d)[:900]}')

    # 取第一条，手动模拟匹配
    print('\n【手动模拟：取第一条 change，用它的名字作 ctx】')
    sim = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.listener_data&&x.listener_data.change&&x.listener_data.change.length);
        if(!h) return 'none';
        const ent=h.listener_data.change[0];
        const ldType=Number(h.listener_data.type);
        const name=String(ent[1][0]);
        /* 按通道决定用哪个 ctx 字段 */
        let ctx;
        if(ldType===1) ctx={actionName:name};
        else if(ldType===2) ctx={draw:name};
        else ctx={idle:name};
        window.__l2ListenerApplied=0;
        const ok=window.__l2ListenerApply(ldType, ctx);
        return JSON.stringify({ldType, name, ctx, ok:!!ok,
          applied:window.__l2ListenerApplied||0,
          rowParam:h.param, rowAction:h.action});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {str(sim)[:500]}')

    print('\n【直接调 execL 看是否可用】')
    print(f'  __l2ParamExecRef: {ev("(()=>typeof window.__l2ParamExecRef)()", 20)}')
    print(f'  __l2ParamExecRef(): {ev("(()=>{try{return typeof window.__l2ParamExecRef();}catch(e){return \"EXC:\"+e;}})()", 20)}')
    print(f'  __l2CoreRef(): {ev("(()=>{try{return typeof window.__l2CoreRef();}catch(e){return \"EXC:\"+e;}})()", 20)}')
    print(f'  __l2PSTATE: {ev("(()=>{try{return String(window.__l2PSTATE);}catch(e){return \"EXC:\"+e;}})()", 20)}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
