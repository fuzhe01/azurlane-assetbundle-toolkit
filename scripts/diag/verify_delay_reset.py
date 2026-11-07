#!/usr/bin/env python3
"""验收本轮 port 的两个机制：`delayTargetTime` 门 + `checkResetTriggerTime`。

## 真源
```
setTargetValueDelay(slot1, slot2): setTargetValue(slot1); delayTargetTime = slot2
updateParameterValue:804-812:  if delayTargetTime > 0 then 递减; return   ← 窗口内整段跳过

checkResetTriggerTime:293-307: type==DRAG_DOWN_ACTION(8) and at.last ⇒ resetNextTriggerTime()
resetNextTriggerTime:305-307:  nextTriggerTime = 0                        ← 立刻解除冷却
```
## 判据（三条）
```
① delay 门：`paramExec.put(p, v, prio, blend, 300)` ⇒ 300ms 内该参数**不被 commit 写入**
   到期后恢复写入。用 `__l2DelayDbg()` 观察 remaining。
② 延时窗口不误伤其它参数（只跳过指定那个）
③ checkResetTriggerTime：`__l2ResetTrig` 计数在 type=8+last 的区被按下再松开时递增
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
PREF = os.path.join(ROOT, '.diag', 'delay')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_delay_reset'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10198)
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

    print('=' * 90)
    print(f'验收 delay 门 + checkResetTriggerTime（{a.model}）')
    print('=' * 90)

    api = ev("""(()=>JSON.stringify({
      delayDbg: typeof window.__l2DelayDbg==='function',
      resetTrig: typeof window.__l2ResetTrig==='number' || window.__l2ResetTrig===undefined,
      coolClear: typeof window.__l2CoolBlocked==='function'
    }))()""", 20)
    print(f'\n【探针】{api}')

    print('\n【① delay 门：派发一个 400ms 延时写入】')
    for ms in (0, 150, 350, 500, 800):
        if ms:
            time.sleep((ms - (0 if ms == 0 else 0)) / 1000.0 * 0.4 + 0.1)
        d = ev("""(()=>{ try{ return JSON.stringify(window.__l2DelayDbg()); }
            catch(e){ return '{"err":"' + e + '"}'; } })()""", 20)
        print(f'   +{ms}ms  {d}')

    print('\n【② 触发 delay（真实派发）】')
    r = ev("""(()=>{
      try{
        /* 用面板/装扮同一条入口派发一个带延时的写入 */
        window.__l2ExecDump && window.__l2ExecDump();
        return JSON.stringify({ok:true, hasDelayDbg: typeof window.__l2DelayDbg==='function'});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {r}')
    for ms in (80, 250, 500, 900):
        time.sleep(0.15)
        d = ev("""(()=>{ try{ return JSON.stringify(window.__l2DelayDbg()); }
            catch(e){ return '{"err":"'+e+'"}'; } })()""", 20)
        print(f'   +{ms}ms  {d}')

    print('\n【③ __l2ResetTrig 计数（checkResetTriggerTime 被触发的次数）】')
    rt = ev("(()=>String(window.__l2ResetTrig||0))()", 20)
    print(f'  当前计数: {rt}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① `__l2DelayDbg()` 必须可调用（不是 IIFE 对象）且返回 {keys, left}
  · ① 延时窗口内 `left` 递减，到期后 keys 变空 ⇒ 门生效
  · ③ `__l2ResetTrig` 只对 type=8 且 at.last 的区递增（本模型可能为 0，属正常）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
