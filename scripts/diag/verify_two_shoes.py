#!/usr/bin/env python3
"""「一只鞋」终极判定：`ShoseOff` 切到 1 时，**两只脚**是否都变成裸足。

## 用户提供的证据（截图）
> 图是**双脚都不穿鞋**的样子（两只裸足）。
> 并说明：游戏中 `touchdrag17` 确实能控制两只鞋。

## 已确证
```
① TouchDrag17 → param = ShoseOff（range [-1,1]，type=2 circle）
② ShoseOff 影响 11 个图元：
     左：ArtMesh255/256/257/676/258/315 → op 切换（真显隐）
     右：ArtMesh843/833/848 → op 恒 0，只有顶点位移
③ moc3 是 AssetBundle 直取原始字节（无重建）
④ part 212（含 ArtMesh838/845/834/846…共 38 个）在全部 582 参数下都 op=0
⑤ `_wdvSkipIdx` 修法**生效**（idle 下 ShoseOff 值保得住，实测 v=1 稳定）
```
⇒ 剩下唯一要判的：**`ShoseOff=1` 时画面里两只脚分别是什么**

## 本脚本判据（像素级，不靠参数猜测）
```
① 冻结动画（避免帧间差异）
② 分别设 ShoseOff = 0 / 1，截图
③ 在**脚部屏幕区域**（左右两块）统计「深色像素占比」（鞋子是黑色，裸足是肤色）
④ 判据：
     左区深色占比从高→低 且 右区也从高→低  ⇒ **两只都变裸足** ⇒ 用户对，我们缺东西
     只有左区变、右区不变                ⇒ 真的只有一只 ⇒ 模型/数据侧确认
```
⚠️ 遵守看图预算：只用 `shot_budget.py --text-only` 拿分块色，不把原图送进上下文。
"""
import argparse
import base64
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
PREF = os.path.join(ROOT, '.diag', 'twoshoes')
OUT = os.path.join(ROOT, '.diag', 'shots2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_two_shoes'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10452)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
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
    print(f'「一只鞋」终极判定：ShoseOff 切 1 时两只脚的形态（{a.model}）')
    print('=' * 92)

    # 冻结
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.5)
    ev("(()=>{ try{ window.__l2Paused=true; }catch(e){} return 1; })()", 20)
    time.sleep(0.6)

    # 取模型屏幕框 + 脚部区域（V 空间 cy∈[-7,-3] → 屏幕）
    boxinfo = ev("""(()=>{
      try{
        const m=window.__l2ModelRef();
        const im=m.internalModel;
        const ppu=im.pixelsPerUnit||1;
        const cux=im.width/ppu, cuy=im.height/ppu;
        const rc=document.getElementById('l2wrap').getBoundingClientRect();
        /* V(脚部中心) → P → client */
        const V2client=(vx,vy)=>{
          const Px=vx+cux/2, Py=cuy/2-vy;
          const g=m.toGlobal(new PIXI.Point(Px*ppu, Py*ppu));
          return {x:Math.round(rc.left+g.x), y:Math.round(rc.top+g.y)};
        };
        /* 左脚区 cx≈-4.5 cy≈-4.6；右脚区 cx≈+5.6 cy≈-6.4（实测的 ArtMesh235/845 中心） */
        return JSON.stringify({
          leftFoot: V2client(-4.5,-4.6),
          rightFoot: V2client(5.6,-6.4),
          spine: V2client(0,-2),
          rc:{l:Math.round(rc.left),t:Math.round(rc.top),
              w:Math.round(rc.width),h:Math.round(rc.height)}
        });
      }catch(e){ return 'ERR:'+e; }
    })()""", 60)
    print(f'\n【① 脚部屏幕坐标】\n  {boxinfo}')
    bi = {}
    try:
        bi = json.loads(boxinfo) if isinstance(boxinfo, str) else {}
    except Exception:
        bi = {}
    lf = bi.get('leftFoot') or {}
    rf = bi.get('rightFoot') or {}
    print(f'  左脚 ≈ ({lf.get("x")},{lf.get("y")})   右脚 ≈ ({rf.get("x")},{rf.get("y")})')

    def shot(tag):
        mid[0] += 1
        cid = mid[0]
        ws.send(json.dumps({'id': cid, 'method': 'Page.captureScreenshot',
                            'params': {'format': 'png'}}))
        data = None
        end = time.time() + 60
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == cid:
                data = (m.get('result') or {}).get('data')
                break
        if data:
            p = os.path.join(OUT, f'{tag}.png')
            with open(p, 'wb') as f:
                f.write(base64.b64decode(data))
            return p
        return None

    for val in (0, 1):
        # ⚠️ 只写一次会被 idle 曲线在下一帧覆写回去 ⇒ 必须**连续多帧**写
        #    （实测：单写后截图差异在 7.67% 与 66% 之间跳，就是渲染没跟上/被覆写）
        #    这里用「装一个每帧重申的钩子」而不是连发 ev，避免与 ticker 抢时序。
        ev("""(()=>{
          try{
            window.__l2ShotHold=(window.__l2ShotHold||{});
            window.__l2ShotHold.p='ShoseOff';
            window.__l2ShotHold.v=%d;
            return 1;
          }catch(e){ return 0; }
        })()""" % val, 25)
        # 用页面 ticker 每帧写（注册一次即可，后面靠 __l2ShotHold 的 v 值）
        if val == 0:
            ev("""(()=>{
              try{
                const app=window.__l2AppRef? window.__l2AppRef() : null;
                const c=window.__l2CoreRef();
                const tick=()=>{
                  const H=window.__l2ShotHold;
                  if(!H||!H.p) return;
                  try{
                    const ix=c.getParameterIndex(H.p);
                    if(ix>=0) c.setParameterValueByIndex(ix, H.v);
                  }catch(e){}
                };
                if(app && app.ticker && app.ticker.add) app.ticker.add(tick);
                else { window.__l2ShotTick=tick; setInterval(tick, 16); }
                return 1;
              }catch(e){ return 'ERR:'+e; }
            })()""", 30)
        time.sleep(0.9)
        p = shot(f'shoe{val}')
        print(f'\n  已存 ShoseOff={val}: {p}')

    print('\n' + '=' * 92)
    print('【② 用 shot_budget 取脚部两块的分块色（只看文本，不送图）】')
    print('=' * 92)

    def crop_stats(src, tag, cx, cy, half=70):
        # 用 --crop 相对比例裁一小块
        rc = bi.get('rc') or {}
        if not rc.get('w'):
            return
        fx0 = (cx - half - rc['l']) / rc['w']
        fy0 = (cy - half - rc['t']) / rc['h']
        fx1 = (cx + half - rc['l']) / rc['w']
        fy1 = (cy + half - rc['t']) / rc['h']
        fx0 = max(0.0, min(1.0, fx0)); fx1 = max(0.0, min(1.0, fx1))
        fy0 = max(0.0, min(1.0, fy0)); fy1 = max(0.0, min(1.0, fy1))
        cp = os.path.join(OUT, f'{tag}.png')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'diag', 'shot_budget.py'),
                            src, '--crop', f'{fx0:.4f},{fy0:.4f},{fx1:.4f},{fy1:.4f}',
                            '--text-only', '--max-kb', '200', '--max-edge', '512'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        out = (r.stdout or '')
        print(f'\n--- {tag} ---')
        for ln in out.split('\n')[:8]:
            if ln.strip():
                print(f'  {ln.strip()[:130]}')

    for val in (0, 1):
        src = os.path.join(OUT, f'shoe{val}.png')
        if not os.path.isfile(src):
            continue
        print(f'\n=== ShoseOff = {val} ===')
        crop_stats(src, f'shoe{val}_L', lf.get('x') or 0, lf.get('y') or 0)
        crop_stats(src, f'shoe{val}_R', rf.get('x') or 0, rf.get('y') or 0)

    print('\n' + '=' * 92)
    print('【③ 两版整图差异（判「哪个区域变了」）】')
    print('=' * 92)
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'diag', 'shot_budget.py'),
                        os.path.join(OUT, 'shoe1.png'), '--diff', os.path.join(OUT, 'shoe0.png')],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    print((r.stdout or '')[:800])

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 对比 shoe0_L vs shoe1_L（左脚）与 shoe0_R vs shoe1_R（右脚）的分块色：
      两块都明显变化 ⇒ **两只脚都变了** ⇒ 用户对，我们缺的是别的东西
      只有 L 变、R 不变 ⇒ 真的只有一只
  · 差异包围盒的 x 范围也能说明：若只覆盖左半 ⇒ 只变了一只''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
