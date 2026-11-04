#!/usr/bin/env python3
"""补齐 5 条「参数不存在」的值域（上次读太早，页面未就绪）。

## 诊断
`param_range_truth.py` 单独跑能读到 gaoxiong_7 的 Touch_drag19/20/21（i=15/16/17），
但 `t12_conflict_v2.py` 批量跑时读到 `{missing:true}`。
⇒ 差异在**就绪等待**：批量的 wait 循环是「ev 返回 True 就 break」，
但第一个模型时页面刚加载，`__l2ModelRef` 可能已在但 `coreModel` 参数表还没就绪。

## 修法
单模型、长等待、带参数数校验（paramN>0 才算就绪）。
"""
import argparse
import json
import os
import subprocess
sys_ok = True
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
CACHE = os.path.join(ROOT, '.diag', 'param_range_cache.json')

TARGETS = {
    'gaoxiong_7': ['Touch_drag21', 'Touch_drag19', 'Touch_drag20'],
    'tianlangxing_5': ['touch_drag20'],
    'xinzexi_5': ['touch_drag20'],
}

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))


def read_one(model, params, port):
    import chrome_tree
    import websocket
    import paths as P

    PREF = os.path.join(ROOT, '.diag', 'fix_%s' % model)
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
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}&_t={int(time.time()*1000)}'],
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
        return None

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
                    return None
                return r.get('result', {}).get('value')
        return None

    # 严格就绪：参数数 > 0
    ready = False
    for _ in range(80):
        time.sleep(1)
        n = ev("(()=>{try{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
               "if(!(m&&m.internalModel&&m.internalModel.coreModel)) return -1;"
               "const c=m.internalModel.coreModel;"
               "const ids=(c._model&&c._model.parameters&&c._model.parameters.ids)||[];"
               "return ids.length;}catch(e){return -2;}})()", 15)
        if isinstance(n, int) and n > 0:
            ready = True
            print(f'      就绪（参数 {n} 个）')
            break
    if not ready:
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return None
    time.sleep(2)

    v = ev(f"""(()=>{{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const out={{}};
      for(const pn of {json.dumps(params)}){{
        const i=c.getParameterIndex(pn);
        out[pn]= i>=0? [+c.getParameterMinimumValue(i), +c.getParameterMaximumValue(i)]
                     : {{missing:true}};
      }}
      return JSON.stringify(out);
    }})()""", 30)

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        return json.loads(v) if isinstance(v, str) else None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9968)
    a = ap.parse_args()

    cache = {}
    if os.path.isfile(CACHE):
        cache = json.load(open(CACHE, encoding='utf-8'))

    print('=' * 90)
    print('补齐 5 条 missing 值域（严格就绪 + 单独跑）')
    print('=' * 90)

    for i, (mk, ps) in enumerate(TARGETS.items()):
        print(f'\n[{i+1}/{len(TARGETS)}] {mk} / {ps}')
        r = read_one(mk, ps, a.port + i)
        if not r:
            print('      ✗ 读取失败')
            continue
        print(f'      {r}')
        cur = cache.get(mk) or {}
        cur.update(r)
        cache[mk] = cur
        json.dump(cache, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('      → 已更新缓存')

    print('\n' + '=' * 90)
    print('【最终缓存】')
    print('=' * 90)
    for mk, mp in cache.items():
        print(f'  {mk}')
        for p, v in mp.items():
            print(f'     {p:<22} {v}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
