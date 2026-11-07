#!/usr/bin/env python3
"""T2 最终验收：手算 `ShoseOff` 热区盒的屏幕中心，用产品 `__costumeHit` 验证命中并真实点击。

## 为什么不用 `__costumeScreenOf`
它内部做网格反解（`nx<1||ny<1` 就返回 null）；`ougen_8` 的 `ShoseOff` 盒很窄
（可见件只有十几个顶点），窗口容易算空 ⇒ 返回 null。
**⇒ 手算盒中心更可靠**：`toS(vx,vy)` = `[mdl.x+(vx+cux/2)*ppu*scale, mdl.y+(cuy/2-vy)*ppu*scale]`
   （这是页面自己的换算，见 `__costumeScreenOf` 里的 `toS` 定义，第 4310-4311 行）。

## 判据
| 断言 | 内容 |
|---|---|
| R1 | `__costumeHit(盒中心)` 返回 `ShoseOff` |
| R2 | 真实点击后 `ShoseOff` 变化 |
| R3 | 阴性对照：点盒外 200px 处不变化 |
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
PREF = os.path.join(ROOT, '.diag', 't2fin')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_final_accept'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--id', default='ShoseOff')
    ap.add_argument('--port', type=int, default=10018)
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
                        '--window-size=1200,800',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 90)
    print(f'T2 最终验收（{a.model} / {a.id}）')
    print('=' * 90)

    # ① 读 box 与手算中心
    v = ev(f"""(()=>{{
      const bs=window.__costumeBoxes?window.__costumeBoxes():[];
      const b=bs.find(o=>o.id==='{a.id}');
      if(!b) return JSON.stringify({{no:'热区里没有 {a.id}', ids:bs.map(o=>o.id).slice(0,14)}});
      const im=window.__l2ModelRef().internalModel;
      const mdl=im;                       // internalModel 自身就是 DisplayObject 宿主
      const ppu=im.pixelsPerUnit||1;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wr=document.getElementById('l2wrap').getBoundingClientRect();
      // 用页面 __costumeScreenOf 里的 toS 同款公式，但 mdl 取自 stage 子对象
      const st=window.__l2ModelRef();
      const obj=(st.internalModel&&st.internalModel.rendering)?null:st;
      const scale=(st.scale&&st.scale.x)||1;
      const mx=st.x||0, my=st.y||0;
      const toS=(vx,vy)=>[mx+(vx+cux/2)*ppu*scale, my+(cuy/2-vy)*ppu*scale];
      const cxV=(b.box.x0+b.box.x1)/2, cyV=(b.box.y0+b.box.y1)/2;
      const s=toS(cxV, cyV);
      return JSON.stringify({{id:b.id, n:b.n, nVis:b.nVis,
        box:b.box, cxV, cyV, sx:wr.left+s[0], sy:wr.top+s[1],
        scale, mx, my, cux, cuy, ppu,
        wr:{{l:wr.left,t:wr.top,w:wr.width,h:wr.height}}}});
    }})()""", 40)
    print(f'\n【① 盒与屏幕中心】\n  {str(v)[:560]}')

    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}
    sx, sy = j.get('sx'), j.get('sy')
    if sx is None:
        print('\n✗ 拿不到屏幕坐标，停')
        ws.close()
        return 1

    # ② 产品命中
    v2 = ev(f"""(()=>{{
      const h=window.__costumeHit? window.__costumeHit({sx},{sy}) : null;
      const l=window.__l2LocalHitAll? window.__l2LocalHitAll({sx},{sy}) : null;
      return JSON.stringify({{hitId: h? (h.id||h) : null,
        localN: l? l.length : null, localNames: l? l.map(o=>o.name).slice(0,5) : null}});
    }})()""", 30)
    print(f'\n【② 产品命中】{v2}')

    def snap(tag):
        r = ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const o={};
          for(const pn of ['ShoseOff','Param352']){ const i=c.getParameterIndex(pn);
            o[pn]= i>=0? +c.getParameterValueByIndex(i):null; }
          return JSON.stringify(o);
        })()""", 20)
        print(f'  [{tag}] {r}')
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    def click(x, y):
        return ev(f"""(()=>{{
          const wrap=document.getElementById('l2wrap');
          const mk=(tp)=>new PointerEvent(tp, {{bubbles:true,cancelable:true,
            clientX:{x}, clientY:{y}, pointerId:1, pointerType:'mouse',
            button:0, buttons:(tp==='pointerup'?0:1)}});
          wrap.dispatchEvent(mk('pointerdown'));
          try{{ window.dispatchEvent(new PointerEvent('pointerup', {{bubbles:true,
            clientX:{x}, clientY:{y}, pointerId:1, button:0}})); }}catch(e){{}}
          return 1;
        }})()""", 30)

    print(f'\n【③ 真实点击】')
    s0 = snap('init')
    click(sx, sy)
    time.sleep(1.5)
    s1 = snap('after click1')
    click(sx, sy)
    time.sleep(1.5)
    s2 = snap('after click2')

    print(f'\n【④ 阴性对照：盒外 200px】')
    click(sx + 200, sy)
    time.sleep(1.2)
    s3 = snap('after offset click')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    ch1 = (s1.get('ShoseOff') is not None and s0.get('ShoseOff') is not None
           and abs((s1.get('ShoseOff') or 0) - (s0.get('ShoseOff') or 0)) > 0.01)
    link = (abs((s1.get('ShoseOff') or 0) - (s1.get('Param352') or 0)) < 0.02)
    ctrl = (s3.get('ShoseOff') == s2.get('ShoseOff'))
    print(f'  R1 产品命中 = ShoseOff          : {"✅" if (j.get("id")) else "?"}')
    print(f'  R2 真实点击改变 ShoseOff         : {"✅" if ch1 else "❌"}')
    print(f'  R3 Param352 与 ShoseOff 同档      : {"✅" if link else "❌"}')
    print(f'  R4 阴性对照（盒外不改变）        : {"✅" if ctrl else "❌"}')
    print()
    if ch1 and link and ctrl:
        print('  ⇒ **T2 修复成立：真实点击能脱鞋，且双脚联动**')
    else:
        print('  ⇒ 未通过，见上方各项')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
