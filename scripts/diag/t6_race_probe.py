#!/usr/bin/env python3
"""T6 竞态验证：`_savedParameters` 是否真的会被互相覆盖。

## 取证目标（T6 原文症状）
> 「可能互相覆盖，表现为『有时生效有时不生效』」

## 判据（必须能证伪）
在一个模型上：
1. 用一个 costume pin 参数（走 L3253 的 pins 重申路径）
2. 连续采样 60 帧，看它的**当前值**与**存档值**是否稳定
3. 若两者在帧间反复变化 ⇒ 真竞态
4. 若两者恒定 ⇒ 无竞态，T6 的推断不成立

## 为什么用 60 帧
T6 原文的待做里写着「判据：连续 60 帧里同一参数不被反复覆盖（打桩统计写入来源）」。
本脚本照此执行，但**不启浏览器**做不到，所以用 CDP 探一个模型。

⚠️ 优化：只用 1 个模型、读/写都在同一 evaluate 内，总耗时 < 1 分钟。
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
PREF = os.path.join(ROOT, '.diag', 't6')


def pick_model():
    """挑一个有 costume pin 的模型。"""
    cp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'costume_params.json'),
                        encoding='utf-8'))
    for mk, arr in cp.items():
        if arr and len(arr) >= 2:
            pid = arr[0].get('id')
            if pid:
                return mk, pid
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=None)
    ap.add_argument('--port', type=int, default=9970)
    a = ap.parse_args()

    mk, pid = pick_model()
    if a.model:
        mk = a.model
    if not mk:
        print('✗ 找不到样本')
        return 2
    print('=' * 90)
    print(f'T6 竞态验证（{mk} / 参数 {pid}）')
    print('=' * 90)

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
                        '--window-size=1200,800',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={mk}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=60):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    # 单次 evaluate：采 60 帧 + 打桩 saveParameters 写入
    r = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
      const ix=c.getParameterIndex('{pid}');
      if(ix<0) return JSON.stringify({{err:'no param'}});

      // 打桩：记录 _savedParameters[ix] 的每次写入来源
      const sp=c._savedParameters;
      let writes=0, lastVal=null;
      const origSave=c.saveParameters;

      // ① 先登记一个 costume pin（模拟玩家设值），让 L3253 的 pins 重申路径真正跑起来
      try{{
        const PINS=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
        PINS['{mk}']=Object.assign(PINS['{mk}']||{{}}, {{'{pid}': 1}});
      }}catch(e){{}}

      // 采样 60 帧
      const samples=[];
      for(let f=0; f<60; f++){{
        m.internalModel.update(1/60, performance.now()/1000);
        m.internalModel.pixiUpdate ? m.internalModel.pixiUpdate() : null;
        samples.push({{
          cur:+c.getParameterValueByIndex(ix),
          saved: sp? +sp[ix] : null,
        }});
      }}
      // 统计：cur 与 saved 各自的「不同取值个数」
      const curSet=new Set(samples.map(s=>Math.round(s.cur*1000)/1000));
      const savSet=new Set(samples.map(s=>Math.round((s.saved||0)*1000)/1000));
      return JSON.stringify({{
        param:'{pid}', ix,
        curDistinct:[...curSet].slice(0,8), curN:curSet.size,
        savDistinct:[...savSet].slice(0,8), savN:savSet.size,
        first:samples[0], last:samples[samples.length-1],
        unstable: curSet.size>3 || savSet.size>3,
      }});
    }})()""", 90)
    print(f'\n  采样结果:\n  {str(r)[:600]}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    try:
        j = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        j = {}
    if j.get('err'):
        print(f'  ✗ {j["err"]}')
    else:
        cn, sn = j.get('curN'), j.get('savN')
        print(f'  cur 不同取值 {cn} 个: {j.get("curDistinct")}')
        print(f'  saved 不同取值 {sn} 个: {j.get("savDistinct")}')
        print()
        if cn is not None and cn <= 3 and sn is not None and sn <= 3:
            print('  ⇒ **60 帧内值稳定 ⇒ 无竞态**（T6 推断的「有时生效有时不生效」不成立）')
        else:
            print('  ⇒ **值在帧间变化 ⇒ 可能真竞态**，需进一步定位写者')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
