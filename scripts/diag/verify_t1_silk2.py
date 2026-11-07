#!/usr/bin/env python3
"""验证 T1（丝袜固定）—— **修正版**。

## 上一版的仪器缺陷（必须记下）
```
`__l2CostumeById(id)` 的实现是 `costumeToggle(it)` —— **只接受 1 个参数，语义是 toggle**
我传的第二个参数 `1` 被**静默忽略** ⇒ 实际是「切换」而不是「设为 1」

实测证据（diag_stock1.py）：
  Stock1: 归0后 pin=0 → 调一次 → pin=1  ✅（恰好需要 toggle 一次）
  Stock2: 归0后 pin=**1**（没归到）→ 调一次 → pin=**0** ❌（反而关掉了）
⇒ 上一版 `verify_t1_silk.py` 报的「Stock2 保住 1」是 toggle 的副作用，不是真相
```

## 本版判据（先归位，再 toggle 一次）
```
① 读 pin 当前值
② 若 pin != 目标 ⇒ 调一次 `__l2CostumeById(id)`（toggle）
③ 复读确认 pin == 目标
④ 才进入「播动作、看曲线能否拉回」的主判据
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

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 't1silk2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_t1_silk2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10550)
    a = ap.parse_args()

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
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=150):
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

    a_ = Assert(f'T1 silk v2 {a.model}')

    def read_pin(pid):
        r = ev("""(()=>{ try{
          const pm=(window.__costumePinsByModel||{});
          const k=Object.keys(pm)[0]||'';
          const p=(pm[k]||{})[%s];
          const c=window.__l2CoreRef(); const ix=c.getParameterIndex(%s);
          return JSON.stringify({pin:(p!==undefined)?p:null,
                                 cur:(ix>=0)?+c.getParameterValueByIndex(ix).toFixed(3):null});
        }catch(e){ return 'ERR:'+e; } })()""" % (json.dumps(pid), json.dumps(pid)), 30)
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    def set_pin_to(pid, want):
        """把 pin 设到 want（用 toggle，最多试 3 次）。"""
        for _ in range(3):
            st = read_pin(pid)
            cur = st.get('pin')
            if cur is None:
                cur = 0
            if abs(float(cur) - want) < 1e-6:
                return st
            ev("(()=>{ try{ window.__l2CostumeById(%s); }catch(e){} return 1; })()" % json.dumps(pid), 25)
            time.sleep(0.7)
        return read_pin(pid)

    print('=' * 96)
    print('验证 T1（丝袜固定）· 修正版（先归位再 toggle）')
    print('=' * 96)

    for pid in ('Stock1', 'Stock2'):
        print(f'\n{"="*40} {pid} {"="*40}')
        ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
        time.sleep(1.8)

        # ① 归 0
        st0 = set_pin_to(pid, 0)
        print(f'  归 0 后: {st0}')
        _p0 = st0.get('pin')
        _p0v = 0.0 if _p0 is None else float(_p0)   # None = 从未设过 = 默认 0
        a_.check(f'{pid} 必须能归到 pin=0（前置条件；None 视为 0）',
                 st0, ok=(abs(_p0v) < 1e-6))

        # ③ 阴性：不设值，播 touch_drag3 ⇒ 应停在 0
        ev("(()=>{ try{ window.__l2play('touch_drag3'); }catch(e){} return 1; })()", 25)
        time.sleep(2.2)
        neg = read_pin(pid)
        print(f'  阴性（不设值播 touch_drag3）: {neg}')
        a_.check(f'阴性：{pid} 不设值时应停在 0（证明曲线真的在钉它）',
                 neg, ok=(abs(float(neg.get('cur') or 0)) < 0.3))

        # ① 设 1
        ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
        time.sleep(1.8)
        st1 = set_pin_to(pid, 1)
        print(f'  设 1 后: {st1}')
        # ⚠️ pin=None 表示「从未设过」= 默认 0 ⇒ 必须视为 0，否则假红
        # （实测 Stock2 第一次读到 None，旧判据 `float(None or -9)` 直接判失败）
        _p1 = st1.get('pin')
        _p1v = 0.0 if _p1 is None else float(_p1)
        a_.check(f'{pid} 必须能设到 pin=1（前置条件；None 视为 0）',
                 st1, ok=(abs(_p1v - 1) < 1e-6))

        # ② 播 touch_drag3（含恒 0 定值曲线）⇒ 值应保住 1
        ev("(()=>{ try{ window.__l2play('touch_drag3'); }catch(e){} return 1; })()", 25)
        time.sleep(2.2)
        play = read_pin(pid)
        print(f'  播放中: {play}')
        time.sleep(3.0)
        end = read_pin(pid)
        print(f'  播完 +3s: {end}')

        a_.check(f'播放 touch_drag3 期间 {pid} 必须保住 1（曲线拉不回）',
                 play, ok=(abs(float(play.get('cur') or 0) - 1) < 0.3))
        a_.check(f'播完 {pid} 仍必须保住 1（快照保住）',
                 end, ok=(abs(float(end.get('cur') or 0) - 1) < 0.3))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())