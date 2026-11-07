#!/usr/bin/env python3
"""验收：`idle` 下点 `TouchDrag17` 是否切**两只鞋**（此前只能切一只）。

## 真因（已实测取证）
```
idle.motion3   582 条曲线，**含 ShoseOff 恒 0 定值曲线** ⇒ 每帧覆写用户写入
idle9.motion3  109 条曲线，**不含** ShoseOff ⇒ 写入保得住 ⇒ 两只都切
```
修法：用户点过的装扮参数加入 `_wdvSkipIdx`（`saveParameters` 跳过 ⇒ `loadParameters` 复原成用户值）。

## 判据（四级，全部走产品入口 `__costumeToggle`）
```
① idle 进入后 ShoseOff 存档值（应为 0）
② 点 TouchDrag17 → ShoseOff pins 变到目标档（1）
③ **持续 1.5s 后**（跨多个帧末 loadParameters）ShoseOff 仍为 1 —— 这是核心：
   旧行为下会被 idle 曲线覆写回 0
④ 鞋件 op：至少 4 个鞋相关件（194/195/468/840）跟随翻转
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
PREF = os.path.join(ROOT, '.diag', 'twofeet')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))
SHOE_BITS = [194, 195, 468, 469, 612, 629, 630, 837, 840, 841]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_two_feet'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle')
    ap.add_argument('--port', type=int, default=10184)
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
    time.sleep(4)

    print('=' * 94)
    print(f'验收：{a.pose} 下点 TouchDrag17 是否切两只鞋（{a.model}）')
    print('=' * 94)

    # 切到目标姿态
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(2.5)

    def snap():
        js_bits = json.dumps(SHOE_BITS)
        return ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const cm=window.__l2CommitLast||null;
          const bits={};
          for(const i of %s){ try{ bits[i]=+c.getDrawableOpacity(i).toFixed(2); }catch(e){} }
          const si=c.getParameterIndex('ShoseOff');
          return JSON.stringify({
            cg:(window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||'',
            saved: si>=0 && c._savedParameters? +c._savedParameters[si].toFixed(3):null,
            ext: si>=0? +c.getParameterValueByIndex(si).toFixed(3):null,
            commit: cm, bits});
        })()""" % js_bits, 25)

    print(f'\n【① 进入 {a.pose} 后的基线】')
    ev("(()=>{ window.__l2CommitWatch=new Set(['ShoseOff']); window.__l2CommitLast=null; return 1; })()", 20)
    time.sleep(0.4)
    print(f'  {snap()}')

    print(f'\n【② 通过产品入口点 TouchDrag17（等价点该热区）】')
    # ⚠️ 正确的探针契约：`__costumeToggle(id)` 吃**参数 id 字符串**（不是 box 对象）；
    #    `__l2CostumeById(id)` 直接用 COSTUME 表项（绕过热区几何）。
    #    我上一版传了 box 对象 ⇒ `costumeTarget(it)` 拿到 `lo/hi/def` 全是 undefined
    #    ⇒ 算出目标 0 ⇒ 「点了没反应」——那是**探针用错了契约**，不是产品缺陷。
    r = ev("""(()=>{
      try{
        const a=(window.__costumeToggle? window.__costumeToggle('ShoseOff') : null);
        const b=(window.__l2CostumeById? window.__l2CostumeById('ShoseOff') : null);
        return JSON.stringify({viaBox:a, viaTable:b});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 30)
    print(f'  {r}')

    print('\n【③ 逐点采样（核心：跨多个帧末 loadParameters 后写入是否还在）】')
    for ms in (200, 500, 900, 1400, 2000, 2800):
        time.sleep(0.28 if ms < 500 else 0.5)
        print(f'  +{ms}ms  {snap()}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · `saved` 是关键：它应当保持为点击后的目标值（1），**不被 idle 曲线覆写回 0**
  · ❌ 旧行为：saved 几百毫秒内回到 0 ⇒ 只剩一只鞋响应
  · ✅ 新行为：saved 持续为 1 ⇒ 两只鞋都跟着变（对比 bits 里 194/195 与 468/840/629/630）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
