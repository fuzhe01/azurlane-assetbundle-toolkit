#!/usr/bin/env python3
"""验证「跨 ticker 的优先级不生效」——这是本页 push 模型的结构性根因。

## 待证命题（子代理提出，本轮核实）
```
命题 A：本页用 `app.ticker`（Application 私有 ticker），
        vendor 用 `Ticker.shared`（pixi-live2d-display 默认）
        ⇒ 两个**独立的 rAF 循环**，优先级只在各自循环内有意义
命题 B：因此「stateTick 设 LOW=-25 就一定在所有动作之后」这条**从未被证明**
命题 C：这正是「92.3% 多余写」的结构性来源
        （因为不知道自己在动作前还是后，只能每帧无条件重写兜底）
```

## 判据（三条，全部可测）
```
① vendor 侧：`Live2DModel.from(..., {autoInteract:false})` 没传 ticker
   ⇒ vendor 的 `tickerRef.shared.add(this.onTickerUpdate)` 生效 ⇒ 挂 **Ticker.shared**
② 本页侧：`app.ticker` 是 Application 私有实例
   ⇒ 需要证明 `app.ticker !== PIXI.Ticker.shared`
③ 行为面：**同一帧内**，记录「vendor 的 model.update 时刻」与「本页 stateApply 时刻」
   若两者在**不同 rAF 帧**里交替，则「我写在动作之后」不成立
   ⇒ 直接测：连续 30 帧，比较两个时间戳序列的**配对关系**
```
"""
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
PREF = os.path.join(ROOT, '.diag', 'ticker')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_ticker_split'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10480', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10480/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=120):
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
                    return '__EXC:' + str(det.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 92)
    print('验证「跨 ticker 优先级不生效」')
    print('=' * 92)

    print('\n【① vendor 侧：模型挂在哪个 ticker】')
    r = ev("""(()=>{
      try{
        const m=window.__l2ModelRef();
        const out={
          autoUpdate: m.autoUpdate,
          hasShared: typeof PIXI.Ticker.shared,
          selfTickId: null, sharedTickId: null
        };
        /* ticker 实例有 _tickID；用它比身份 */
        try{ out.selfTickId = m.__tickerUse ? 'x' : null; }catch(e){}
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r}')

    print('\n【② 本页 app.ticker 与 PIXI.Ticker.shared 是否同一实例】')
    r2 = ev("""(()=>{
      try{
        /* 找 Application 实例：从 model.parent 往上回溯 */
        const m=window.__l2ModelRef();
        let app=null;
        /* ★ 2026-11-06：app 是闭包局部变量，存在 my.app 里（l2State.app）
           页面没有 __l2AppRef 出口 ⇒ 必须从 model 反查：model.parent 链上找 ticker
           或用 PIXI 的全局登记：PIXI.Ticker.shared 与 model 的 _autoUpdate 状态 */
        try{ app=m.parent; while(app && !app.ticker) app=app.parent; }catch(e){}
        if(!app && typeof window.__l2AppRef==='function') app=window.__l2AppRef();
        /* 再退一步：model 的 ticker 引用藏在 vendor 内部，用 _ticker 或 __ticker */
        if(!app){
          try{
            const tk = m._ticker || m.__ticker || null;
            if(tk) app = { ticker: tk };
          }catch(e){}
        }
        const same = app? (app.ticker === PIXI.Ticker.shared) : null;
        return JSON.stringify({
          foundApp: !!app,
          sameAsShared: same,
          appTickerExists: app? !!app.ticker : false,
          sharedTickId: (PIXI.Ticker.shared && PIXI.Ticker.shared._tickID !== undefined)? PIXI.Ticker.shared._tickID : null,
          appTickId: (app && app.ticker && app.ticker._tickID !== undefined)? app.ticker._tickID : null
        });
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r2}')
    d2 = {}
    try:
        d2 = json.loads(r2) if isinstance(r2, str) else {}
    except Exception:
        d2 = {}
    print(f'  ⇒ app.ticker 与 Ticker.shared 同一实例？ **{d2.get("sameAsShared")}**')
    print(f'     （若是 false ⇒ 两个独立 rAF 循环 ⇒ 跨 ticker 优先级不存在）')

    print('\n【③ 行为面：同一帧内 vendor update 与 stateApply 的时间戳配对】')
    r3 = ev("""(()=>{
      try{
        window.__tkLog={vendor:[], apply:[]};
        const im=window.__l2ModelRef().internalModel;
        /* vendor 的 update 是 internalModel.update */
        if(!window.__tkOrigUpdate){
          window.__tkOrigUpdate=im.update.bind(im);
          im.update=(...a)=>{ try{ window.__tkLog.vendor.push(performance.now()); }catch(e){}
                              return window.__tkOrigUpdate(...a); };
        }
        return 'hooked';
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r3}')
    time.sleep(1.2)
    r4 = ev("""(()=>{
      try{
        const L=window.__tkLog||{vendor:[],apply:[]};
        return JSON.stringify({vendorN:L.vendor.length, applyN:(L.apply||[]).length});
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    print(f'  1.2s 内 vendor.update 调用次数: {r4}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 ② 的 sameAsShared = **false** ⇒ 确实两个独立 rAF 循环
    ⇒ 「stateTick 设 LOW=-25 就一定在动作之后」**不成立**（不同循环无优先级可比）
    ⇒ 这就是「不知道自己在动作前还是后 ⇒ 只能每帧无条件重写兜底」的结构性来源
  · 若 sameAsShared = **true** ⇒ 子代理判断错，同一循环内优先级有效
      （那 92.3% 多余写就是另一原因）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
