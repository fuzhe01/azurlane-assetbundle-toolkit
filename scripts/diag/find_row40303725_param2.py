#!/usr/bin/env python3
"""S818 反推 40303725 目标参数（第二轮：靠"写入后是否有可见效果"判别）。

## S817 的发现
```
值域 [0,1] 的候选 5 个：ButtHeart2 / BoobHeart / HeartEyes / ShowStar / L2dPlusShowStar
但播 touch_idle11 期间 **全部恒 0**（曲线不驱动它们）
⇒ 与曲线末值 1 的推断矛盾 ⇒ 说明 **touch_idle11 的曲线不驱动目标参数**
  （curve_nature 里 ButtHeart2/BoobHeart 标 anim，但实测值不动
   ⇒ 那只是"表里有曲线段但被 pin/优先级压住，或段值本身恒 0"）
```

## 新判据：用「写入后 drawable 是否变化」反推
```
对每个 [0,1] 候选参数：
  ① 记录它驱动的 drawable 集合与各自 opacity
  ② 写入 1（经 paramExec.put，最高优先级）
  ③ 再读 opacity ⇒ **有变化的就是目标参数**（它控制可见图元）
  ④ 阴性对照：写入 0 恢复，opacity 应回原样
⇒ 这个判据有区分力：不驱动任何图元的参数（如 ShowStar 可能只在特定组可见）变化为 0

## 为什么这能定位
```
`listener_data.change` 的存在意义 = **让玩家点击后看到效果**
⇒ 目标参数必然驱动**可见图元**
⇒ 逐个试写并观察像素/opacity 变化，最直接的判别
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
CANDS = ['ButtHeart2', 'BoobHeart', 'HeartEyes', 'ShowStar', 'L2dPlusShowStar',
         'ButtHeart1', 'KissShow']


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 14200
    prof = os.path.join(ROOT, '.diag', 's818_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--autoplay-policy=no-user-gesture-required',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling', URL + '?ship=' + MODEL],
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
                ws = websocket.create_connection(tt[0], timeout=200, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def ev(expr, t=150):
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
                    return 'EXC:' + str(d.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(7.0)

    print('')
    print('=' * 96)
    print('S818 用「写入后 drawable 是否变化」反推 40303725 的目标参数')
    print('=' * 96)

    # 每个候选：写入 1 → 量 opacity 变化 → 写回 0
    R = """(async ()=>{
      const t=ms=>new Promise(r=>setTimeout(r,ms));
      try{
        const c=window.__l2CoreRef&&window.__l2CoreRef();
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
        if(!c||!im||!pe) return JSON.stringify({err:'missing'});
        const names=%s;
        const out={};
        /* 读全部 drawable opacity 的辅助 */
        const snapOp=function(){
          try{
            const n=c.getDrawableCount?c.getDrawableCount():0;
            const arr=new Array(n);
            for(let i=0;i<n;i++){ arr[i]=+c.getDrawableOpacity(i).toFixed(3); }
            return arr;
          }catch(e){ return null; }
        };
        /* 找每个参数驱动哪些 drawable（用值变化探测） */
        for(const n of names){
          const ix=c.getParameterIndex(n);
          if(ix<0){ out[n]={err:'NOT_FOUND'}; continue; }
          const maxv=c.getParameterMaximumValue(ix);
          /* 基线（全部归 0） */
          c.setParameterValueByIndex(ix, 0); c.update();
          const base=snapOp();
          /* 写入 max */
          c.setParameterValueByIndex(ix, maxv); c.update();
          const hi=snapOp();
          /* 统计变化 */
          let changed=0, maxDelta=0, changedIdx=[];
          if(base&&hi){
            for(let i=0;i<base.length;i++){
              const d=Math.abs(hi[i]-base[i]);
              if(d>0.01){ changed++; if(d>maxDelta) maxDelta=d;
                if(changedIdx.length<6) changedIdx.push(i); }
            }
          }
          /* 还原 */
          c.setParameterValueByIndex(ix, 0); c.update();
          out[n]={max:maxv, changed:changed,
                  maxDelta:+maxDelta.toFixed(3), idx:changedIdx};
        }
        return JSON.stringify(out);
      }catch(e){return JSON.stringify({err:String(e&&e.message||e)});}
    })()""" % _j.dumps(CANDS)
    raw = ev(R, 90)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:400]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])

    print('\n  %-18s %-6s %-9s %-10s %s' % ('参数', 'max', '改变件数', '最大Δ', '改变的 drawable'))
    rows = []
    for n in CANDS:
        x = d.get(n) or {}
        if x.get('err'):
            print('  %-18s %s' % (n, x['err'])); continue
        rows.append((n, x.get('changed') or 0, x.get('maxDelta') or 0))
        print('  %-18s %-6s %-9s %-10s %s'
              % (n, x.get('max'), x.get('changed'), x.get('maxDelta'),
                 str(x.get('idx'))[:40]))

    print('')
    print('=' * 96)
    rows.sort(key=lambda r: (-r[1], -r[2]))
    vis = [r for r in rows if r[1] > 0]
    if not vis:
        print('⇒ ❌ 所有候选写入后都**不驱动任何 drawable**')
        print('   ⇒ 说明该行的目标参数不是这 5 个之一，或需要特定组（如 idle8）才可见')
    else:
        print('⇒ 按"改变件数"降序（驱动可见图元的才可能是目标）：')
        for n, c, dm in rows:
            flag = '★' if c > 0 else ' '
            print('   %s %-18s 改变 %-4d 件 最大Δ=%s' % (flag, n, c, dm))
        print()
        print('   ⚠️ 注意：多个参数都可能驱动件 ⇒ 单靠此判据不足以唯一定位')
        print('   ⇒ 需再交叉「真源 range=[0,1]」+「touch_idle24 是 const」两条')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())