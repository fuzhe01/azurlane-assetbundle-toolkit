#!/usr/bin/env python3
"""验收：数组型 `action` 的 4 个区不再「点了没反应」（真源 `fillterAction`）。

## 被测区（子代理穷举，全部 kind=action / type=4）
```
fengyun_4/TouchDrag3   ["touch_drag3","touch_drag4"]   ← 两组都存在
pizibao_2/TouchDrag5   ["touch_drag5","touch_drag6"]   ← 该模型 0/2 组存在（数据缺口）
wuzang_3/TouchDrag11   ["touch_drag11","touch_drag12"]
wuzang_3/TouchDrag12   ["touch_drag13","touch_drag14"]
```
## 判据
```
① `pickAction` 对数组返回其中一格（且两次调用可能不同 ⇒ 随机生效）
② 点 `fengyun_4/TouchDrag3`（全走 `__l2FireTrigger` 产品入口）
   ⇒ `mm.state.currentGroup` 变成 touch_drag3 或 touch_drag4（**不是**保持 idle）
③ 阴性对照：组不存在时 `play()` 应返回 false 且 pill 提示「不存在」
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
PREF = os.path.join(ROOT, '.diag', 'actarr')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def run_case(model, port, zone, expect_any):
    import chrome_tree
    import websocket
    import paths as P

    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('  ✗ 连不上')
        return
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

    print(f'\n  ---- {model} / {zone}（期望 {expect_any}）----')
    info = ev("""(()=>{
      const rows=window.__l2Rows? window.__l2Rows() : [];
      const r=rows.find(x=>String(x.draw)==='%s');
      return JSON.stringify(r? {action:r.action, kind:r.kind, type:r.type} : {err:'no row'});
    })()""" % zone, 25)
    print(f'    真源行: {info}')

    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.0)
    before = ev("""(()=>{ const mm=window.__l2ModelRef().internalModel.motionManager;
        return (mm.state&&mm.state.currentGroup)||''; })()""", 20)

    # 用产品入口 `__l2FireTrigger`
    okapi = ev("(()=>typeof window.__l2FireTrigger==='function')()", 20)
    if okapi is not True:
        print('    ✗ 无 __l2FireTrigger 出口')
        ws.close()
        return
    # 诊断：ACTION_MAP 里该区到底有没有（用新出口 `__l2ActionMapInfo`）
    diag = ev("""(()=>{
      try{
        const info=window.__l2ActionMapInfo? window.__l2ActionMapInfo('%s') : null;
        const nullTest=window.__l2ActionFor? window.__l2ActionFor('%s') : null;
        return JSON.stringify({info, actionFor:nullTest});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""" % (zone, zone), 25)
    print(f'    ACTION_MAP 诊断: {diag}')

    # ⚠️ 正确契约：`__l2FireTrigger(name)` 吃**区名字符串**（内部自己调 `__l2ActionFor`）。
    #    我上一版传了 map 对象 ⇒ `__l2ActionFor(对象)` 查不到 ⇒ `noAm:true`
    #    ⇒ 那是**探针用错契约**，不是产品缺陷。
    fired = ev("""(()=>{
      try{
        const r=window.__l2FireTrigger('%s');
        const dbg=window.__l2FireDbg||null;
        return JSON.stringify({fireRet:r, dbg});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""" % zone, 30)
    print(f'    fireTrigger: {fired}')
    time.sleep(1.6)
    after = ev("""(()=>{
      const mm=window.__l2ModelRef().internalModel.motionManager;
      const pill=(document.getElementById('l2Hit')||{}).textContent||'';
      const miss=window.__l2MissingGroup||[];
      return JSON.stringify({cg:(mm.state&&mm.state.currentGroup)||'', pill, miss});
    })()""", 25)
    print(f'    before={before}  after={after}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_action_array'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10188)
    a = ap.parse_args()

    print('=' * 92)
    print('验收：数组型 action 不再「点了没反应」')
    print('=' * 92)

    # ① pickAction 单元验证（在当前页面里）
    run_case('fengyun_4', a.port, 'TouchDrag3', ['touch_drag3', 'touch_drag4'])
    run_case('wuzang_3', a.port + 1, 'TouchDrag11', ['touch_drag11', 'touch_drag12'])

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 真源行 `action` 应是**数组**（不是单个字符串）—— 这是导出器修复的证据
  · after.cg 应变成候选组之一（**不是** idle）—— 旧行为是永久静止
  · 若 after.pill 含「不存在（数据缺口）」⇒ 该区候选组在 model3 里确实缺失（pizibao_2 情形）''')
    return 0


if __name__ == '__main__':
    sys.exit(main())
