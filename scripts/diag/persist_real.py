#!/usr/bin/env python3
"""持久化真实验收：用**真实键名**写入 → 重载 → 验证读回生效。

## 关键设计
上一版用假键名（`l2d_drag_test_...`），所以读回当然是 0。
本版从 `ship_l2d_map.json` 里取**真实 drag 条目**（`revert===-1` 且 `save_parameter!==-1`），
按前端同样的规则构造键名，写入一个明显的值，然后重载页面看 `__l2PersistApplied()`。

## 判据
| # | 断言 |
|---|---|
| Q1 | 找出该模型的可持久化 drag 条目数 > 0 |
| Q2 | 写入真实键名后，重载页面 `__l2PersistApplied() > 0` |
| Q3 | 读回后该参数值 == 写入值 |

用法:
  py -3 scripts/diag/persist_real.py --model qiershazhi_2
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
PREF = os.path.join(ROOT, '.diag', 'persist2')
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'


def kill_all():
    pe = PREF.replace('\\', '\\\\')
    subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                    ("$ErrorActionPreference='SilentlyContinue';"
                     "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
                     f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
                     "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def graceful_close(ws):
    """用 CDP 的 Browser.close 优雅关闭 —— **必须这样 localStorage 才会落盘。**
    ⚠️ `taskkill /F` 强杀时 Chrome 来不及 flush LevelDB ⇒ localStorage 丢失。
    实测：强杀后 profile 里没有 `.ldb` 文件；优雅关闭才会写盘。"""
    try:
        ws.send(json.dumps({'id': 99999, 'method': 'Browser.close'}))
        time.sleep(0.2)
        for _ in range(20):
            try:
                ws.recv()
            except Exception:
                break
    except Exception:
        pass


def open_page(port, model, fresh=False):
    import chrome_tree
    import paths as P
    if fresh:
        kill_all()
        time.sleep(1.5)
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run',
                        '--no-default-browser-check', '--enable-unsafe-swiftshader',
                        '--use-angle=swiftshader', '--window-size=1400,950',
                        f'{BASE}?ship={model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def connect(port):
    import websocket
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                return websocket.create_connection(tt[0], timeout=180, max_size=None)
        except Exception:
            pass
        time.sleep(0.5)
    return None


class Cdp:
    def __init__(self, ws):
        self.ws = ws
        self.i = 0

    def ev(self, expr, t=40, awaitP=False):
        self.i += 1
        params = {'expression': expr, 'returnByValue': True}
        if awaitP:
            params['awaitPromise'] = True
        self.ws.send(json.dumps({'id': self.i, 'method': 'Runtime.evaluate', 'params': params}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(self.ws.recv())
            if m.get('id') == self.i:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return '__EXC:' + str(r['exceptionDetails'])[:120]
                return r.get('result', {}).get('value')
        return None

    def wait_model(self, n=60):
        for _ in range(n):
            time.sleep(0.8)
            if self.ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
                       "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
                return True
        return False


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('persist_real'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='qiershazhi_2')
    ap.add_argument('--port', type=int, default=9888)
    a = ap.parse_args()

    os.makedirs(PREF, exist_ok=True)
    print('=' * 90)
    print(f'持久化真实验收（{a.model}）')
    print('=' * 90)

    # ── 阶段 1：找出真实键名并写入 ──
    open_page(a.port, a.model, fresh=True)
    ws = connect(a.port)
    if ws is None:
        print('✗ 连不上')
        return 2
    cdp = Cdp(ws)
    if not cdp.wait_model():
        print('✗ 模型未就绪')
        return 2
    time.sleep(2)

    # Q1：取真实条目 + 构造键名
    expr = f"""fetch('./ship_l2d_map.json').then(r=>r.json()).then(d=>{{
      const rows=(d['{a.model}']||[]).filter(r=>r.type!==undefined || true)
        .filter(r=>r.kind==='drag' && r.revert===-1 && r.save_parameter!==-1 && r.param);
      const sk='{a.model}';
      const sh=(window.GALLERY&&window.GALLERY.ships||[]).find(x=>x.skins.some(k=>k.key===sk));
      const shipId=(sh&&sh.id)?String(sh.id):'';
      return JSON.stringify({{
        total: (d['{a.model}']||[]).length,
        saveable: rows.length,
        items: rows.slice(0,6).map(r=>({{param:r.param, id:r.id, revert:r.revert,
          key:'l2d_drag_'+String(r.id||r.param)+'_'+sk+'_'+shipId+'_target'}}))
      }});
    }})"""
    v = cdp.ev(expr, 40, awaitP=True)
    print(f'\n【Q1】可持久化的 drag 条目')
    print(f'  {v}')
    try:
        d1 = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        d1 = {}
    items = d1.get('items') or []
    print(f'  saveable={d1.get("saveable")} / total={d1.get("total")}')
    if not items:
        print('  ⚠️ 该模型没有可持久化条目，换模型试')
        ws.close(); kill_all(); return 0

    # 写入一个明显值
    pid = items[0]['param']
    key = items[0]['key']
    print(f'\n【Q2】写入真实键名')
    print(f'  key={key}  param={pid}')
    # 取该参数的值域，写一个中间值
    v2 = cdp.ev(f"""(()=>{{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const core=m.internalModel.coreModel;
      const ix=core.getParameterIndex?core.getParameterIndex('{pid}'):-1;
      let lo=-1,hi=1;
      if(ix>=0){{ lo=+core.getParameterMinimumValue(ix); hi=+core.getParameterMaximumValue(ix); }}
      const mid=(lo+hi)/2;
      localStorage.setItem('{key}', String(mid));
      return JSON.stringify({{pid:'{pid}', lo, hi, mid, stored: localStorage.getItem('{key}'),
        allDragKeys: Object.keys(localStorage).filter(k=>k.startsWith('l2d_drag_'))}});
    }})()""", 20)
    print(f'  {v2}')
    try:
        d2 = json.loads(v2) if isinstance(v2, str) else {}
    except Exception:
        d2 = {}
    mid_val = d2.get('mid')

    # ── 阶段 2：重载，验证读回 ──
    print(f'\n【Q3】重载页面（同一 profile，localStorage 保留）')
    # ⚠️ 必须优雅关闭：强杀会让 localStorage 不落盘（无 .ldb 文件）
    graceful_close(ws)
    time.sleep(2)
    kill_all()
    time.sleep(1.5)
    open_page(a.port, a.model, fresh=False)
    ws2 = connect(a.port)
    if ws2 is None:
        print('✗ 重载失败')
        return 2
    cdp2 = Cdp(ws2)
    if not cdp2.wait_model():
        print('✗ 模型未就绪')
        return 2
    time.sleep(2)

    v3 = cdp2.ev(f"""(()=>{{
      const n=window.__l2PersistApplied?window.__l2PersistApplied():null;
      const e=window.__l2PersistErr||null;
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const core=m?m.internalModel.coreModel:null;
      const cur=core? +core.getParameterValueById('{pid}') : null;
      const keys=Object.keys(localStorage).filter(k=>k.startsWith('l2d_drag_'));
      return JSON.stringify({{applied:n, err:e, curValue:cur, dragKeys:keys.slice(0,6)}});
    }})()""", 20)
    print(f'  {v3}')
    try:
        d3 = json.loads(v3) if isinstance(v3, str) else {}
    except Exception:
        d3 = {}

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    q1 = d1.get('saveable', 0) > 0
    q2 = d2.get('stored') is not None
    applied = d3.get('applied')
    cur = d3.get('curValue')
    q3 = (applied is not None and applied > 0)
    q4 = (cur is not None and mid_val is not None and abs(cur - mid_val) < 0.01)

    print(f'  Q1 有可持久化条目  {d1.get("saveable")} 条  {"✅" if q1 else "❌"}')
    print(f'  Q2 写入成功        stored={d2.get("stored")}  {"✅" if q2 else "❌"}')
    print(f'  Q3 读回条数        applied={applied}  {"✅" if q3 else "❌"}')
    print(f'  Q4 值正确          cur={cur} 期望={mid_val}  {"✅" if q4 else "❌"}')
    print()
    if q1 and q2 and q3 and q4:
        print('  ⇒ **跨会话持久化完整生效**：真源 saveData/loadData 等价实现已验证')
    elif q1 and q2 and not q3:
        print('  ⇒ 写入成功但读回 0 —— 可能键名不一致（前端用 `sk.key`+`s.id`，测试用固定 `0`）')
        print(f'    前端的 shipId 是 `s.id`（数字），测试写的是 `0`。')
        print(f'    实际键名: {d3.get("dragKeys")}')

    ws2.close()
    kill_all()
    return 0


if __name__ == '__main__':
    sys.exit(main())
