#!/usr/bin/env python3
"""复验「idle 一只鞋」——这次按用户真实路径：**切过待机变体之后**再点。

## 为什么 §271 的验收漏了
当时只验了「进入 idle → 点 TouchDrag17 → 保持 1」，**没有先切别的待机变体**。
而 `_writeDefaults`（切变体时调）原来用 `_wdvSkipIdx = _skip`（整体赋值）
⇒ 把点击时 add 的装扮参数索引清空 ⇒ 之后再点就失效。

## 判据（四条，覆盖用户真实路径）
```
① 直接进 idle → 点 → saved/commit 停在 1
② **切到 idle9 再切回 idle**（触发 _writeDefaults）→ 点 → 仍停在 1   ← 关键
③ 切到 idle5（另一个变体）→ 点 → 仍停在 1
④ `__l2WdvDbg()` 的 `total` 应包含点击加的索引（`/total` >= `/skip`）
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
PREF = os.path.join(ROOT, '.diag', 'twofeet2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_twofeet_after_switch'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10212)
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
    print(f'复验「idle 一只鞋」——含**切变体后**的真实路径（{a.model}）')
    print('=' * 92)

    def play(pose):
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 25)
        time.sleep(1.4)

    def snap(tag):
        v = ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const i=c.getParameterIndex('ShoseOff');
          const cm=window.__l2CommitLast||null;
          const bits={};
          for(const k of [194,195,468,840,612]){
            try{ bits[k]=+c.getDrawableOpacity(k).toFixed(2); }catch(e){}
          }
          return JSON.stringify({
            cg:(window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||'',
            saved: i>=0&&c._savedParameters? +c._savedParameters[i].toFixed(3) : null,
            commit: cm, bits,
            wdv: (window.__l2WdvDbg? window.__l2WdvDbg() : null)
          });
        })()""", 25)
        print(f'  {tag}: {v}')
        return v

    ev("(()=>{ window.__l2CommitWatch=new Set(['ShoseOff']); window.__l2CommitLast=null; return 1; })()", 20)

    print('\n【① 直接进 idle → 点 → 应停 1】')
    play('idle')
    snap('点前')
    ev("(()=>{ try{ window.__l2CostumeById('ShoseOff'); }catch(e){} return 1; })()", 25)
    time.sleep(1.4)
    ev("(()=>{ window.__l2CommitLast=null; return 1; })()", 20)
    time.sleep(1.0)
    snap('点后(+1.4s)')

    print('\n【② 切到 idle9 再切回 idle（触发 _writeDefaults）—— 关键：saved 应**保持 1**】')
    play('idle9')
    play('idle')
    snap('切回后（关键判据）')
    time.sleep(1.6)
    ev("(()=>{ window.__l2CommitLast=null; return 1; })()", 20)
    time.sleep(1.0)
    snap('切回后 +1.6s（应仍为 1）')
    print('  ⚠️ 这里**不再点击** —— ShoseOff 已在 1，再点会被 `costumeTarget`')
    print('     正确地板回 0（那是开关行为，不是 bug）。原测试误把「再点=切回」')
    print('     当成了「被曲线覆写」，导致假红。')

    print('\n【③ 切到 idle5（不同变体）→ 点一次（此时为 0，点后应变 1）】')
    play('idle5')
    snap('切到 idle5')
    ev("(()=>{ try{ window.__l2CostumeById('ShoseOff'); }catch(e){} return 1; })()", 25)
    time.sleep(1.4)
    ev("(()=>{ window.__l2CommitLast=null; return 1; })()", 20)
    time.sleep(1.0)
    snap('点后(+1.4s)')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 三处「点后」的 commit.saved 都应停在**点击后的目标档**（不会被曲线覆写回 0）
  · `wdv` 里的 `/total` 应 >= `/skip`（说明用户点击的索引没被切变体清掉）
  · 若第 ② 步失败而第 ① 步成功 ⇒ 正是 `_wdvSkipIdx` 被整体赋值的老 bug''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
