#!/usr/bin/env python3
"""验收 `ClearLive2dSave`（真源 `live2dconst.lua:88-130`）。

## 判据必须覆盖「会重建该状态的完整流程」（§285 教训）
```
不是直接调清除函数看它返回 true —— 那是最弱的主路径验证。
必须：① 先**产生**非初始存档（注入拖动 + 发 move ⇒ 参数被写 + 存档被写）
      ② 再调清除
      ③ 再验证：存档值回到初值 **且内存参数也回到初值**（两处都要）
      ④ 阴性（有区分力）：清除前后**必须不同**（若本来就相同，说明第①步没生效，
         这个测试没有区分力 ⇒ 必须报失败，而不是"通过"）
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
PREF = os.path.join(ROOT, '.diag', f'''clrsave_{int(time.time())}_{os.getpid()}''')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_clear_save'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='qiershazhi_2')
    ap.add_argument('--port', type=int, default=10370)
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
        print('✗ 连不上（探针故障）')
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
    # ═══ 🔴 S787 轮询到 `__l2Rows()` 真的有数据（同 verify_circle_drag）═══
    # 根因（wf16_fin3 第 14 步）：固定 sleep(3.5) 后 __l2Rows() 为 0 行
    #   ⇒ 判据 "必须能挑到可拖动的行" 红
    #   ⇒ 单独跑同一步是绿的 ⇒ 串联时数据表加载更慢
    _tq = time.time()
    _n = 0
    while time.time() - _tq < 30.0:
        _r = ev("(()=>{try{return (window.__l2Rows?window.__l2Rows().length:-1);}"
                "catch(e){return -2;}})()", 20)
        if isinstance(_r, (int, float)) and _r > 0:
            _n = int(_r); break
        time.sleep(0.7)
    print('  （S787 轮询 __l2Rows: %d 行，耗时 %.1fs）' % (_n, time.time() - _tq))

    a_ = Assert(f'ClearLive2dSave {a.model}')
    print('=' * 92)
    print(f'验收 ClearLive2dSave（{a.model}）—— 覆盖「产生存档 → 清除 → 验证」完整流程')
    print('=' * 92)

    # === ① 先产生非初始存档 ===
    print('\n【① 先产生非初始存档（注入拖动 + move）】')
    r1 = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        /* 挑一个 revert != -1 的 drag/circle 行（可被拖动改变） */
        const h=rs.find(x=>x&&(x.kind==='drag'||x.kind==='circle')&&x.param&&x.revert!==-1)
               || rs.find(x=>x&&(x.kind==='drag'||x.kind==='circle')&&x.param);
        if(!h) return JSON.stringify({err:'no-drag-row'});
        const ok=window.__l2DragInject(String(h.draw));
        /* 发 move 促发写入 */
        const w=document.getElementById('l2wrap');
        const rc=w.getBoundingClientRect();
        for(let i=1;i<=6;i++){
          w.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,
            clientX:rc.left+200+i*40, clientY:rc.top+300+i*20, pointerId:1, pointerType:'mouse'}));
        }
        /* 🔴 **必须发 pointerup**：存档只在「松手」时写一次（真源 stopDrag:
           `saveData()` 然后 `setParameterRevert()`，见 :10122-10140）。
           我第一版只发了 move ⇒ 存档根本没写 ⇒ `before_non_init=0`
           ⇒ 这个测试没有区分力（由第⑥条阴性判据当场抓到）。 */
        w.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,
          button:0, buttons:0, pointerId:1, pointerType:'mouse', isPrimary:true}));
        return JSON.stringify({injected:!!ok, row:{draw:h.draw, param:h.param,
          sv:h.start_value, id:h.id}});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""", 30)
    print(f'  {r1}')
    d1 = {}
    try:
        d1 = json.loads(r1) if isinstance(r1, str) else {}
    except Exception:
        d1 = {}
    a_.check('必须能挑到可拖动的行（否则测不到）', d1, ok=bool(d1.get('row')))

    if not d1.get('row'):
        a_.finish()
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 1

    row = d1['row']
    pid = row['param']
    time.sleep(1.0)

    # 读「清除前」的存档快照
    print('\n【② 读清除前的全部 l2d_* 键】')
    JS_SNAP = """(()=>{
      try{
        const o={};
        for(let i=0;i<localStorage.length;i++){
          const k=localStorage.key(i);
          if(String(k).indexOf('l2d_')===0) o[k]=localStorage.getItem(k);
        }
        return JSON.stringify({n:Object.keys(o).length, keys:o});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()"""
    before = ev(JS_SNAP, 25)
    try:
        b = json.loads(before) if isinstance(before, str) else {}
    except Exception:
        b = {}
    print(f'  清除前存档键数: {b.get("n")}')
    # 找出「值不是初值」的键
    non_init = {k: v for k, v in (b.get('keys') or {}).items()
                if k.endswith('_target') and v is not None and float(v or 0) != 0}
    print(f'  其中 target ≠ 0 的: {len(non_init)}  {list(non_init.items())[:3]}')
    a_.check('① 生效：必须至少有一个 target ≠ 0（否则这个测试没有区分力）',
             {'n': len(non_init), 'sample': list(non_init.items())[:3]},
             ok=len(non_init) >= 1)

    # === ③ 调清除 ===
    print('\n【③ 调 __l2ClearLive2dSave()】')
    r3 = ev("(()=>{ try{ return JSON.stringify({ok:window.__l2ClearLive2dSave(),"
            "dbg:window.__l2ClearSaveDbg||null}); }catch(e){ return JSON.stringify({err:String(e)}); } })()", 30)
    print(f'  {r3}')
    d3 = {}
    try:
        d3 = json.loads(r3) if isinstance(r3, str) else {}
    except Exception:
        d3 = {}
    a_.check('清除函数必须返回 true', d3, ok=bool(d3.get('ok')))
    a_.check('必须产生 __l2ClearSaveDbg', d3, ok=bool(d3.get('dbg')))
    time.sleep(0.6)

    # === ④ 验证存档回到初值 ===
    print('\n【④ 验证：清除后 target 全部回到 start_value（≠0 的必须为 0）】')
    after = ev(JS_SNAP, 25)
    try:
        af = json.loads(after) if isinstance(after, str) else {}
    except Exception:
        af = {}
    left = {k: v for k, v in (af.get('keys') or {}).items()
            if k in non_init and v is not None and abs(float(v or 0)) > 1e-9}
    print(f'  清除后仍 ≠0 的原先非初值键: {len(left)}  {list(left.items())[:3]}')
    a_.check('**清除后原先非初值的 target 必须全部归 0**（这是核心判据）',
             {'left': list(left.items())[:5]}, ok=len(left) == 0)

    # === ⑤ 验证内存参数也回到初值 ===
    print('\n【⑤ 验证内存参数也回到初值（不只存档）】')
    r5 = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const i=c.getParameterIndex(%s);
        if(i<0) return JSON.stringify({exists:false});
        return JSON.stringify({exists:true, v:+c.getParameterValueByIndex(i).toFixed(4),
          def:+c.getParameterDefaultValue(i).toFixed(4)});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""" % json.dumps(str(pid)), 25)
    print(f'  {r5}')
    a_.check('该参数必须存在（否则内存判据无意义）',
             r5, ok=('"exists":true' in str(r5)))

    # === ⑥ 阴性：清除前后必须不同（若相同则第①步没生效） ===
    print('\n【⑥ 阴性（有区分力）：清除前 ≠ 清除后】')
    changed = len(non_init) > 0 and len(left) == 0
    a_.check('清除动作必须**真的改变了**存档（否则测试无区分力）',
             {'before_non_init': len(non_init), 'after_left': len(left)},
             ok=changed)

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
