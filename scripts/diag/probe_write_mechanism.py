#!/python
"""核准 coreModel 的 `_savedParameters` 是否存在，以及正确的写入方式。

## 已知
`pin(-1/0/1)` 后读回都是 0 ⇒ 写入完全没生效。
可能原因：
  a) `_savedParameters` 不存在（属性名不对）
  b) `setParameterValueById` 被 clamp
  c) `c.update()` 之后 motion 又写回

## 判据
逐项探测：属性是否存在、写入后**立即**读（不 update）、update 后再读。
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
PREF = os.path.join(ROOT, '.diag', 't2wr')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('probe_write_mechanism'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10118)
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
                    return '__EXC:' + str(det.get('description') or '')[:160]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print('写入机制探测')
    print('=' * 92)

    print('\n【① coreModel 上与「已保存参数」相关的属性】')
    r = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const out=[];
      for(const k in c){
        if(/saved|Save|snapshot|Snapshot/i.test(k)) out.push(k+':'+(typeof c[k])+(Array.isArray(c[k])?'[len='+c[k].length+']':''));
      }
      // 也在原型链上找
      let p=Object.getPrototypeOf(c), lvl=0;
      while(p&&lvl<4){
        for(const k of Object.getOwnPropertyNames(p)){
          if(/saved|Save|snapshot/i.test(k)) out.push('proto'+lvl+'.'+k);
        }
        p=Object.getPrototypeOf(p); lvl++;
      }
      return JSON.stringify([...new Set(out)]);
    })()""", 30)
    print(f'  {r}')

    print('\n【② 写入 → 立即读（不 update）】')
    r2 = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const ix=c.getParameterIndex('ShoseOff');
      const before=+c.getParameterValueByIndex(ix);
      try{ c.setParameterValueById('ShoseOff', 1); }catch(e){}
      const afterNoUpdate=+c.getParameterValueByIndex(ix);
      return JSON.stringify({before, afterNoUpdate, ix});
    })()""", 25)
    print(f'  {r2}')

    print('\n【③ update 之后再读】')
    r3 = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const ix=c.getParameterIndex('ShoseOff');
      try{ c.update(); }catch(e){}
      return JSON.stringify({afterUpdate:+c.getParameterValueByIndex(ix)});
    })()""", 25)
    print(f'  {r3}')

    print('\n【④ _savedParameters[48] 的实际值 + 下几帧】')
    ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      try{ c.setParameterValueById('ShoseOff', 1); c._savedParameters[48]=1; }catch(e){}
      return 1;
    })()""", 20)
    print('  saved[48] =', ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      return JSON.stringify({saved48:c._savedParameters[48], cur:+c.getParameterValueByIndex(48)});
    })()""", 20))
    for i in range(3):
        time.sleep(0.3)
        print('  ', ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          return JSON.stringify({cur:+c.getParameterValueByIndex(48), saved48:c._savedParameters[48]});
        })()""", 20))

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ② 若 afterNoUpdate=1 ⇒ 写入立即生效 ⇒ 问题是 update 后被覆盖
  · ③ 若 afterUpdate=0 ⇒ update() 内部复原（loadParameters）
  · ④ 若持续 0 ⇒ 每帧被复原 ⇒ **必须写 _savedParameters 或走产品入口**''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
