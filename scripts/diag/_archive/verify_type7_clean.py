#!/usr/bin/env python3
"""验收 `type=7`（`DRAG_LISTENER_EVENT`）执行层 —— 干净重写版。

## 判据（四条，含两条阴性对照）
```
① 数据面：listener_data 已导出，type=7 的 31 行全带
② 阳性：`__l2ListenerApply(row.ld.type, ctx)` 用该行自己的 change 名字作 ctx ⇒ ok=true, applied>0
③ 阴性 A（名字不命中）：同通道、ctx 名字全是垃圾 ⇒ ok=false, applied=0
④ 阴性 B（通道不命中）：同 ctx、通道传 99 ⇒ ok=false, applied=0
```
第 ③④ 条是**必须有区分力**的阴性对照 —— 否则「阳性通过」没有意义。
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
PREF = os.path.join(ROOT, '.diag', 'type7b')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

JS_FIND = """(()=>{
  try{
    const rs=(window.__l2Rows? window.__l2Rows():[]);
    const t7=rs.filter(x=>x&&x.type===7);
    const ld=rs.filter(x=>x&&x.listener_data);
    const h=ld.find(x=>x.listener_data.change && x.listener_data.change.length
                      && x.listener_data.change[0][1] && x.listener_data.change[0][1].length);
    if(!h) return JSON.stringify({withLD:ld.length, type7:t7.length, row:null});
    const ent=h.listener_data.change[0];
    return JSON.stringify({withLD:ld.length, type7:t7.length,
      row:{param:h.param, ldType:h.listener_data.type, mode:ent[0],
           name:String(ent[1][0]), val:ent[2], start:h.start_value}});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='suweiaitongmeng_3')
    ap.add_argument('--port', type=int, default=10274)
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
    print(f'验收 type=7（{a.model}）')
    print('=' * 88)

    d = ev(JS_FIND, 25)
    print(f'\n【① 数据面】{d}')
    try:
        info = json.loads(d) if isinstance(d, str) else {}
    except Exception:
        info = {}
    row = info.get('row')
    if not row:
        print('  ✗ 该模型无可测的 listener_data.change 行')
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 3

    pid = row.get('param') or info.get('row', {}).get('param')
    if not pid:
        # 有些行的 param 是空（`draw=""`）⇒ 换一条有 param 的
        print('  ⚠️ 该行 param 为空，重新挑一条带 param 的')
        d2 = ev("""(()=>{
          try{
            const rs=(window.__l2Rows? window.__l2Rows():[]);
            const h=rs.find(x=>x&&x.listener_data&&x.listener_data.change&&x.param);
            if(!h) return JSON.stringify({row:null});
            const ent=h.listener_data.change[0];
            return JSON.stringify({row:{param:h.param, ldType:h.listener_data.type,
              mode:ent[0], name:String(ent[1][0]), val:ent[2], start:h.start_value}});
          }catch(e){ return JSON.stringify({row:null}); }
        })()""", 25)
        try:
            info2 = json.loads(d2) if isinstance(d2, str) else {}
        except Exception:
            info2 = {}
        row = info2.get('row')
        if not row:
            print('  ✗ 仍无可用行')
            return 3
    pid = row['param']
    ldtype = row['ldType']
    nm = row['name']
    print(f'  目标: param={pid}  listenerType={ldtype}  mode={row["mode"]}  '
          f'name={nm}  val={row["val"]}  start={row["start"]}')

    def call(ch, name):
        """调 __l2ListenerApply，返回 (ok, applied)"""
        expr = ("(()=>{ try{ window.__l2ListenerApplied=0;"
                "const ok=window.__l2ListenerApply(%d, {draw:%s, actionName:%s, idle:null, param:%s});"
                "return JSON.stringify({ok:!!ok, applied:(window.__l2ListenerApplied||0)});"
                "}catch(e){ return JSON.stringify({err:String(e)}); } })()"
                % (ch, json.dumps(name), json.dumps(name), json.dumps(pid)))
        r = ev(expr, 25)
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {'raw': r}

    print('\n【② 阳性：通道=该行 listenerType，ctx 名字=该行 change 里的名字】')
    pos = call(ldtype, nm)
    print(f'  {pos}')

    print('\n【③ 阴性 A：同通道，ctx 名字换成绝不存在的垃圾】')
    negA = call(ldtype, '__zzz_no_such_name__')
    print(f'  {negA}')

    print('\n【④ 阴性 B：同 ctx，通道换成不存在的 99】')
    negB = call(99, nm)
    print(f'  {negB}')

    print('\n【⑤ 写入面：阳性之后该参数应进 commit】')
    ev("(()=>{ window.__l2CommitWatch=new Set([%s]); window.__l2CommitLast=null; return 1; })()"
       % json.dumps(pid), 20)
    time.sleep(0.9)
    cm = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
    print(f'  commit: {cm}')

    ok_pos = bool(pos.get('ok')) and (pos.get('applied') or 0) > 0
    ok_negA = (not negA.get('ok')) and (negA.get('applied') or 0) == 0
    ok_negB = (not negB.get('ok')) and (negB.get('applied') or 0) == 0

    print('\n' + '=' * 88)
    print('【结论】')
    print('=' * 88)
    print(f'  ① 数据面 withLD={info.get("withLD")} type7={info.get("type7")}')
    print(f'  ② 阳性       {"✅" if ok_pos else "✗"}  {pos}')
    print(f'  ③ 阴性A名字  {"✅" if ok_negA else "✗"}  {negA}')
    print(f'  ④ 阴性B通道  {"✅" if ok_negB else "✗"}  {negB}')
    print(f'  ⑤ commit     {cm}')
    print()
    print('  ⇒ 三条都必须过；阴性有任何一条"也通过"就说明判据没有区分力')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0 if (ok_pos and ok_negA and ok_negB) else 1


if __name__ == '__main__':
    sys.exit(main())
