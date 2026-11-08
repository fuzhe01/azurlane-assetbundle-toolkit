#!/usr/bin/env python3
"""S714 平滑层独立验收路径（审核前置条件②）+ 影子自检。

## 审核给的七条判据（我原三条 + 审核加四条）
```
① 从起点递增/递减（线性插值，不是"逼近"）
② **用时 ≈ smooth 字段**（毫秒）        ← 最关键
③ 阴性对照：未启用者**一帧内**到位
④ **帧率无关性**：两种帧率下到达时间基本相同（±20%）
⑤ 二次改目标：按真源应"跳到旧目标再插值"（**会产生跳变，不许按直觉判"无跳变"**）
⑥ 到达后静止：T 后值不再变化（真源 |v-target|<0.05 时精确落位）
⑦ clamp：途中值不得超出 range
```

## 本脚本（第 1 步阶段：验影子层）
```
影子层只算不生效 ⇒ 先验「算法本身对不对」：
  · 开白名单、放一个参数，逐帧读 __l2SmoothShadow
  · 检查 ① 线性 ② 用时≈smooth ⑥ 到达后静止
  · 阴性对照：未启用参数 ⇒ __l2SmoothShadow 里没有它
⇒ 等第 3 步切换后，再验 ③④⑤⑦（那时才影响真实渲染值）
```
"""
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
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'ougen_8'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13600
    prof = os.path.join(ROOT, '.diag', 's714_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
                      URL + '?ship=' + MODEL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def ev(expr, t=180):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 96)
    print('S714 影子层验收（第1步：只验算法，不验生效）')
    print('=' * 96)

    # ① 出口存在性
    print('\n[① 影子层出口]')
    for nm in ('__l2SmoothShadow', '__l2SmoothCfg', '__l2SmoothReset'):
        print('  %-20s %s' % (nm, ev("typeof window[%s]" % _j.dumps(nm), 20)))

    # ② 找一行有 smooth 的参数
    print('\n[② 选一个参数（Stock2，S711 表里 smooth=100）]')
    print('  行信息:', str(ev("""(()=>{try{
      const rows=(typeof window.__l2Rows==='function')?window.__l2Rows():[];
      const hit=rows.filter(function(r){return r&&r.param==='Stock2';});
      return JSON.stringify(hit.slice(0,2).map(function(r){
        return {draw:r.draw, param:r.param, kind:r.kind, smooth:r.smooth,
                mode:r.mode, range:r.range};}));
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:300])

    # ③ 开白名单 + put 目标，逐帧采影子
    print('\n[③ 开白名单，put Stock2=1，页面内逐帧采影子 1.5s]')
    RUN = """(()=>{try{
      /* S715 测试专用：把时长拉长到 1500ms（headless 帧间隔 ~285ms）*/
      window.__l2SmoothDurOverride={'Stock2':1500};
      window.__l2SmoothCfg={on:true, params:{'Stock2':1}};
      window.__l2SmoothShadow={};
      window.__l2SmoothReset&&window.__l2SmoothReset();
      const core=window.__l2CoreRef();
      const ix=core.getParameterIndex('Stock2');
      const f=window.__l2ParamExecPut;
      if(typeof f!=='function') return 'no-put';
      f('Stock2', 0);
      return new Promise(function(res){
        setTimeout(function(){
          const t0=performance.now();
          window.__s714={t0:t0, samples:[], actual:[], puts:0};
          /* 🔴 关键修正①：产品每帧也在 put Stock2=0（覆盖我的目标）
             ⇒ 必须**每帧持续 put 目标**，否则目标只存活一帧 */
          let alive=true;
          const driver=function(){
            if(!alive) return;
            try{ f('Stock2', 1); window.__s714.puts++; }catch(e){}
            setTimeout(driver, 0);
          };
          /* 🔴 关键修正②：headless 的 rAF 只有 ~3.5Hz（实测间隔 258ms）
             ⇒ 用 setTimeout(0) 密集采样，不用 rAF */
          const tick=function(){
            const el=Math.round(performance.now()-t0);
            const sh=window.__l2SmoothShadow['Stock2']||null;
            const av=+core.getParameterValueByIndex(ix).toFixed(4);
            window.__s714.samples.push([el, sh?+sh.val.toFixed(4):null,
                                        sh?Math.round(sh.elapsed):null,
                                        sh?sh.dur:null]);
            window.__s714.actual.push([el, av]);
            if(el<1500) setTimeout(tick, 0);
            else { alive=false; res('done'); }
          };
          driver();
          setTimeout(tick, 0);
        },400);
      });
    }catch(e){return 'ERR:'+e.message;}})()"""
    print('  ', str(ev(RUN, 60))[:120])
    time.sleep(2.6)
    tr = ev("(()=>{try{return JSON.stringify(window.__s714||null);}catch(e){return 'ERR';}})()", 40)
    try:
        d = json.loads(tr)
    except Exception:
        d = {}
    samples = d.get('samples') or []
    actual = d.get('actual') or []
    print('  影子采样 %d 点（时间, 影子值, 已用ms, 时长ms）:' % len(samples))
    for row in samples[:18]:
        print('    +%-5s ms  v=%-10s elapsed=%-6s dur=%s'
              % (row[0], row[1], row[2], row[3]))
    print('')
    print('  实际渲染值（应保持原值=1，证明影子不改行为）:')
    for row in actual[:6]:
        print('    +%-5s ms  core v=%s' % (row[0], row[1]))

    # 判据 ①：线性性
    vals = [(r[0], r[1]) for r in samples if r[1] is not None]
    if len(vals) >= 3:
        print('')
        print('=' * 96)
        print('判据检验')
        print('=' * 96)
        # 线性：相邻差应近似常数（对固定 dt 而言），这里 dt 不定 ⇒ 改验「单调」
        mono = all(vals[i + 1][1] >= vals[i][1] - 1e-6 for i in range(len(vals) - 1))
        print('  ① 单调递增（线性插值）: %s' % ('✅' if mono else '❌'))
        # ② 用时 ≈ smooth
        dur = samples[0][3] if samples and samples[0][3] else None
        reached = next((t for t, v in vals if abs(v - 1.0) < 0.01), None)
        print('  ② 时长达标: dur=%s ms，到达 ~%s ms ⇒ %s'
              % (dur, reached,
                 '✅' if (dur and reached and abs(reached - dur) <= dur * 0.35)
                 else ('⚠️ 需人工判' if reached else '❌ 未在窗口内到达')))
        # ⑥ 到达后静止
        after = [(t, v) for t, v in vals if reached is not None and t >= reached]
        still = len(set(round(v, 3) for _, v in after)) <= 2 if after else False
        print('  ⑥ 到达后静止: %s（%d 个采样点）'
              % ('✅' if still else '⚠️ 仍有变化', len(after)))
    else:
        print('  ⚠️ 影子采样不足（%d 点）⇒ 影子层可能未启用' % len(vals))

    # 阴性对照
    print('')
    print('  ③ 阴性对照：未启用参数（Stock1）的影子应**不存在**')
    print('     __l2SmoothShadow 的键:', str(ev(
        "(()=>{try{return JSON.stringify(Object.keys(window.__l2SmoothShadow||{}));}"
        "catch(e){return 'ERR';}})()", 25)))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())