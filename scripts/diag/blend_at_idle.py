#!/usr/bin/env python3
"""在**待机态**采 paramExec 的内容（动作播放期间按设计不写，所以必须等回待机）。

## 关键认知
`stateApply` 里：
- `P_BASE`（底噪）只在 `!inAction` 写
- `P_STATE`（跨状态量）只在 `!inAction` 写
- `P_COSTUME` / `P_SMOOTH` 无条件写（但要有对应的 pin/tween）

⇒ **刚进页面时正在播 `login` 等入场动作**，所以 cells 恒空。
   必须等回落待机组（`idle` / `idle1` / `idle2`…）才能采到内容。

用法:
  py -3 scripts/diag/blend_at_idle.py --model ougen_8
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
PREF = os.path.join(ROOT, '.diag', 'idleblend')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('blend_at_idle'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9882)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={a.port}',
                        '--remote-allow-origins=*', f'--user-data-dir={PREF}',
                        '--no-first-run', '--no-default-browser-check',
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
                    return '__EXC:' + str(r['exceptionDetails'])[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break

    print('=' * 90)
    print(f'待机态采样 paramExec（{a.model}）')
    print('=' * 90)

    # 强制播一个待机组
    print('\n【0】切到待机组 idle')
    v = ev("""(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const im=m?m.internalModel:null;
      if(!im) return JSON.stringify({err:'no im'});
      const gs=Object.keys((im.motionManager||{}).motionGroups||{});
      const targets=gs.filter(g=>/^idle/i.test(g));
      if(!targets.length) return JSON.stringify({err:'no idle group', gs:gs.slice(0,8)});
      try{ im.motionManager.startMotion(targets[0],0,3); }catch(e){}
      return JSON.stringify({started:targets[0]});
    })()""", 20)
    print(f'  {v}')

    time.sleep(4)

    # 采样
    print('\n【1】采样（间隔 250ms，共 20 次）')
    best = None
    cur = None
    for i in range(20):
        v = ev("(()=>{"
               "const m=window.__l2ModelRef?window.__l2ModelRef():null;"
               "const im=m?m.internalModel:null;"
               "const cg=im&&im.motionManager&&im.motionManager.state"
               "  ? im.motionManager.state.currentGroup : null;"
               "const d=window.__l2ExecDump?window.__l2ExecDump():null;"
               "if(!d) return JSON.stringify({missing:true,cg});"
               "const ks=Object.keys(d);"
               "return JSON.stringify({cg, n:ks.length,"
               " blends:ks.map(k=>d[k].blend).filter(x=>typeof x==='number').length,"
               " b0:ks.filter(k=>d[k].blend===0).length,"
               " b1:ks.filter(k=>d[k].blend===1).length,"
               " sample1:ks.filter(k=>d[k].blend===1).slice(0,5)});"
               "})()", 20)
        try:
            dd = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            dd = {}
        cur = dd.get('cg')
        if dd.get('n', 0) > 0 and (best is None or dd['n'] > best.get('n', 0)):
            best = dd
        if dd.get('b1', 0) > 0:
            best = dd
            break
        time.sleep(0.25)
        # 若掉出待机组，重新播
        if i % 6 == 5 and cur and not str(cur).startswith('idle'):
            ev("""(()=>{
              const m=window.__l2ModelRef?window.__l2ModelRef():null;
              const im=m?m.internalModel:null;
              const gs=Object.keys((im.motionManager||{}).motionGroups||{});
              const t=gs.filter(g=>/^idle/i.test(g));
              if(t.length) try{ im.motionManager.startMotion(t[0],0,3); }catch(e){}
              return 1;
            })()""", 20)

    print(f'  最后看到的组: {cur}')
    if best:
        print(f'  最佳采样: {json.dumps(best, ensure_ascii=False)}')
        b1 = best.get('b1', 0)
        print(f'\n  ⇒ blend 字段数 {best.get("blends")} / Override(0) {best.get("b0")} / '
              f'Additive(1) {best.get("b1")}')
        if b1 > 0:
            print(f'  ✅ 抓到 Additive 项: {best.get("sample1")}')
        else:
            print(f'  ℹ️ 没抓到 Additive 项（该模型 circle 类可能没有 mode=2）')
    else:
        print('  ❌ 仍然全空')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
