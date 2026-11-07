#!/usr/bin/env python3
"""验收冷却/互斥三件套（真源 `live2ddrag.lua:1326-1352`）。

## 真源
```
:2   slot1 = 4                                  ← 缺省 limitTime = 4s
:58  limitTime = limit_time > 0 and limit_time or 4
:1326 triggerAction(): nextTriggerTime = limitTime; isTriggerAtion = true
:1332 isActionTriggerAble():
       type==nil -> false ; "" -> false
       nextTriggerTime - dt >= 0 -> 递减退出 false   ① 冷却倒计时
       isTriggerAtion -> false                        ② 动作进行中互斥
       -> true
:1530 setTriggerActionFlag(b): isTriggerAtion = b
```
## 判据（四条）
```
① 画廊模式（gameMode=false）：`_coolBlocked` **恒 false**（不该拦任何点击）
② 游戏模式（gameMode=true）：`_coolMark(区, 0)` ⇒ **缺省吃 4 秒** ⇒ 立刻 Blocked
③ 游戏模式：`_coolMark(区, 0.3)` ⇒ 0.3 秒后放行（倒计时递减生效）
④ 互斥锁：`_coolMark` 后 `_trigLock` 有该键；`_coolRelease` 后消失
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
PREF = os.path.join(ROOT, '.diag', 'cool')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_cooldown'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10192)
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
    print(f'验收冷却/互斥三件套（{a.model}）')
    print('=' * 92)

    api = ev("""(()=>JSON.stringify({
      blocked: typeof window.__l2CoolBlocked==='function',
      mark: typeof window.__l2CoolMark==='function',
      rel: typeof window.__l2CoolRelease==='function',
      dbg: typeof window.__l2CoolDbg==='function' }))()""", 20)
    print(f'\n【探针】{api}')

    print('\n【① 画廊模式（gameMode=false）⇒ 不该拦】')
    r1 = ev("""(()=>{
      try{
        window.__l2SetOpt('gameMode', false);
        const b1=window.__l2CoolBlocked('TouchDrag17');
        window.__l2CoolMark('TouchDrag17', 0);
        const b2=window.__l2CoolBlocked('TouchDrag17');
        return JSON.stringify({opt:window.__l2Opt(), blockedBefore:b1, blockedAfterMark:b2});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {r1}')

    print('\n【② 游戏模式 + `_coolMark(区, 0)` ⇒ 缺省吃 4 秒】')
    r2 = ev("""(()=>{
      try{
        window.__l2SetOpt('gameMode', true);
        window.__l2CoolMark('TouchDrag17', 0);
        const b=window.__l2CoolBlocked('TouchDrag17');
        const d=window.__l2CoolDbg();
        return JSON.stringify({blocked:b, dbg:d});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {r2}')

    print('\n【③ 冷却倒计时递减（**先释放互斥锁**，只看倒计时那一侧）】')
    # ⚠️ 上一版判据错了：`_coolMark` 会**同时**置 `_coolUntil`（倒计时）和 `_trigLock`（互斥锁），
    #    而真源的互斥锁只在 `setTriggerActionFlag(false)` 时释放 ——
    #    所以「不调 `_coolRelease` 就等 0.3s」**永远 blocked**，那是**真源正确行为**，不是缺陷。
    #    ⇒ 要单独验倒计时递减，必须先 `_coolRelease` 把互斥锁拿掉。
    ev("""(()=>{ try{
        window.__l2SetOpt('gameMode', true);
        window.__l2CoolMark('TouchDrag12', 0.3);
        window.__l2CoolRelease('TouchDrag12');   /* 只保留倒计时 */
        return 1; }catch(e){ return 0; } })()""", 20)
    for ms in (0, 200, 450, 900):
        if ms:
            time.sleep(ms / 1000.0)
        v = ev("""(()=>{ try{ return window.__l2CoolBlocked('TouchDrag12'); }
            catch(e){ return 'ERR'; } })()""", 20)
        print(f'  +{ms}ms blocked={v}  （期望 0/200 → True，450/900 → False）')

    print('\n【④ 互斥锁：mark 后有键，release 后消失】')
    r4 = ev("""(()=>{
      try{
        window.__l2SetOpt('gameMode', true);
        window.__l2CoolMark('TouchDrag9', 0.2);
        const a=window.__l2CoolDbg();
        window.__l2CoolRelease('TouchDrag9');
        const b=window.__l2CoolDbg();
        return JSON.stringify({afterMark:a, afterRelease:b});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {r4}')

    # 收尾：恢复画廊模式（不影响后续测试）
    ev("(()=>{ try{ window.__l2SetOpt('gameMode', false); }catch(e){} return 1; })()", 20)

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ① blockedBefore 与 blockedAfterMark **都应为 false**（画廊模式零影响）
  · ② blocked 应为 **true**，且 dbg.until 含该键（缺省 4 秒生效）
  · ③ +0ms/+200ms 应为 true，+450ms/+900ms 应为 **false**（倒计时递减生效）
  · ④ afterMark.lock 含该键，afterRelease.lock 不含（互斥锁生命周期正确）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
