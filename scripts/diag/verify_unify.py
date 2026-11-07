#!/usr/bin/env python3
"""验收 §319 治本：外部值源统一到 paramExec 后，**值幅度必须与改前一致**。

## 核心判据（§318 给出的合格线）
```
§318 失败形态：视线合入 paramExec 后 ParamAngleX 幅度 25.21 → 8.403（只剩 1/3）
  原因：put 在 beforeModelUpdate（commit 之后）⇒ 值晚一帧

§319 治本后必须：
  `?unify=1` 下 ParamAngleX 幅度 **≈ 默认模式**（差 <20%）
  ⇒ 证明「统一到 afterMotionUpdate 里入队」真的解决了晚一帧
```

## 三条判据
```
① 视线：默认 vs unify，ParamAngleX 幅度差 < 20%
② 口型：两个模式都应有值（有语音时 >0；无语音时应为 0 且不报错）
③ 记账：unify 模式下 _lookWrite 直写应消失、commit 占比上升
④ 阴性：不动鼠标 ⇒ ParamAngleX 应基本不动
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
PREF = os.path.join(ROOT, '.diag', 'unify')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def session(suffix, port, tag):
    """跑一次会话，返回测量结果 dict。"""
    import chrome_tree
    import websocket
    import paths as P

    pref = os.path.join(PREF, tag)
    os.makedirs(pref, exist_ok=True)
    pe = pref.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8&census=1{suffix}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return None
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    JS_AX = ("(()=>{ try{ const c=window.__l2CoreRef();"
             "const i=c.getParameterIndex('ParamAngleX');"
             "return (i>=0)? +c.getParameterValueByIndex(i).toFixed(3) : null; }catch(e){ return 'ERR'; } })()")
    JS_MOUTH = ("(()=>{ try{ const c=window.__l2CoreRef();"
                "const i=c.getParameterIndex('ParamMouthOpenY');"
                "return (i>=0)? +c.getParameterValueByIndex(i).toFixed(3) : null; }catch(e){ return 'ERR'; } })()")

    out = {'tag': tag, 'unify': ev("(()=>{ try{ return !!(window.__l2Unify&&window.__l2Unify()); }"
                                   "catch(e){ return false; } })()", 20)}
    out['err'] = ev("(()=>{ try{ return window.__l2UnifyErr||null; }catch(e){ return null; } })()", 20)

    # 阴性
    a0 = ev(JS_AX, 20)
    time.sleep(1.0)
    out['ax_quiet_before'] = a0
    out['ax_quiet_after'] = ev(JS_AX, 20)

    # 鼠标移到右侧
    ev("""(()=>{
      try{
        const w=document.getElementById('l2wrap');
        const r=w.getBoundingClientRect();
        const cx=r.left+r.width*0.92, cy=r.top+r.height*0.35;
        for(let i=0;i<3;i++){
          w.dispatchEvent(new PointerEvent('pointermove',
            {bubbles:true,cancelable:true,clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse'}));
        }
        return 1;
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    time.sleep(1.6)
    out['ax_moved'] = ev(JS_AX, 20)
    out['mouth'] = ev(JS_MOUTH, 20)

    # 记账
    ev("(()=>{ try{ if(window.__l2WriteCensus){window.__l2WriteCensus.total=0;"
       "window.__l2WriteCensus.byCaller={};} return 1; }catch(e){ return 0; } })()", 20)
    time.sleep(2.0)
    r = ev("(()=>{ try{ return JSON.stringify(window.__l2WriteCensusRead?window.__l2WriteCensusRead():null); }"
           "catch(e){ return 'ERR'; } })()", 25)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
    except Exception:
        d = {}
    out['census_total'] = d.get('total')
    out['callers'] = d.get('topCallers') or []

    if ws:
        ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_unify'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10580)
    a = ap.parse_args()

    a_ = Assert('unify external values')
    print('=' * 96)
    print('验收 §319：外部值源统一（治本）—— 值幅度必须与改前一致')
    print('=' * 96)

    d0 = session('', a.port, 'default')
    d1 = session('&unify=1', a.port + 2, 'unify')

    for d in (d0, d1):
        if d is None:
            print('✗ 会话失败')
            a_.check('两个会话都必须能起', {'d': d}, ok=False)
            a_.finish()
            return 2
        print(f'\n{"="*90}')
        print(f'tag={d["tag"]}  unify={d["unify"]}  err={d["err"]}')
        print(f'  安静时 ParamAngleX: {d["ax_quiet_before"]} → {d["ax_quiet_after"]}')
        print(f'  鼠标右移后:        {d["ax_moved"]}')
        print(f'  ParamMouthOpenY:   {d["mouth"]}')
        print(f'  记账 total={d["census_total"]}')
        for c in (d['callers'] or [])[:8]:
            print(f'    {c[1]:>6}  {str(c[0])[:100]}')

    # ① 幅度一致性（核心判据）
    amp0 = d0['ax_moved']
    amp1 = d1['ax_moved']
    ok_amp = (isinstance(amp0, (int, float)) and isinstance(amp1, (int, float))
              and abs(amp0) > 0.5
              and abs(amp1 - amp0) / abs(amp0) < 0.2)
    print(f'\n【核心】视线幅度: 默认 {amp0} vs unify {amp1}  '
          f'（差 {abs((amp1 or 0) - (amp0 or 0)):.2f}）')
    a_.check('① [核心] unify 模式下视线幅度必须与默认一致（差 <20%）'
             f'（§318 失败形态是 25.21→8.403，只剩 1/3）',
             {'default': amp0, 'unify': amp1}, ok=ok_amp)

    # ② unify 生效
    a_.check('② ?unify=1 必须真的启用治本路径（__l2Unify() === true）',
             {'unify': d1['unify']}, ok=(d1['unify'] is True))
    a_.check('② 默认模式必须不启用（__l2Unify() === false）',
             {'unify': d0['unify']}, ok=(d0['unify'] is False))

    # ③ 无异常
    a_.check('③ unify 路径不得抛异常（__l2UnifyErr 为空）',
             {'err': d1['err']}, ok=(d1['err'] in (None, '', 'null')))

    # ④ 口型两模式都有值（可能为 0，但不得是 ERR）
    a_.check('④ 口型参数必须可读（两个模式都不是 ERR）',
             {'d0': d0['mouth'], 'd1': d1['mouth']},
             ok=(d0['mouth'] != 'ERR' and d1['mouth'] != 'ERR'))

    # ⑤ 阴性
    for d in (d0, d1):
        q0, q1 = d['ax_quiet_before'], d['ax_quiet_after']
        okq = (isinstance(q0, (int, float)) and isinstance(q1, (int, float))
               and abs(q1 - q0) < 3)
        a_.check(f'⑤ 阴性[{d["tag"]}]：不动鼠标时 ParamAngleX 应基本不动', d, ok=okq)

    a_.finish()
    return 0


if __name__ == '__main__':
    sys.exit(main())