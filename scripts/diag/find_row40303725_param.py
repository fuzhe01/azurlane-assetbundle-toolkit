#!/usr/bin/env python3
"""S817 反推 row 40303725 的目标参数（用户提示"游戏中应该有相关参数"）。

## 已知
```
ougen_8 三行同构：
  row 40303724  param=ButtHeart1  change=[[2,["touch_idle11"],12],[2,["touch_idle24"],0]]  range=[0,12]
  row 40303725  param=**空**      change=[[2,["touch_idle11"], 1],[2,["touch_idle24"],0]]  range=[0,1]
  row 40303726  param=KissShow    change=[[2,["touch_idle12"], 7],[2,["touch_idle24"],0]]  range=[0,7]
⇒ 三行结构一致，只是 40303725 缺参数名
⇒ range=[0,1] + 写值 1/0 ⇒ 目标应是**布尔类参数**

## 候选（moc3 582 参数里含 Heart/Show 的）
ButtHeart1 / ButtHeart2 / BoobHeart / KissShow / HeartEyes / ShowStar / L2dPlusShowStar

## 曲线证据（已测）
touch_idle11 里：
  ButtHeart1  [0,0,1,4,4,8,8,12,12,2,12.5,12]  末值 **12**（对应 40303724 的 12）
  ButtHeart2  [0,0,2,10.333,0, 0,10.5,1, 2,12.5,1] 末值 **1** ⇒ **对应 40303725 的 1**
  BoobHeart   [0,0,2,4.083,0, 2,10.333,0, 0,10.5,1, 2,12.5,1] 末值也在末段到 1（形态相似）
  HeartEyes   [0,0,0,12.5,0]                   恒 0 ⇒ **不驱动**
⇒ **ButtHeart2 与 BoobHeart 都可能是候选**，需运行时区分

## 本脚本（运行时判定，不靠猜）
```
① 播 touch_idle11，逐帧采样所有候选参数，找出「末值 = 1」且「值与 1/0 两态」的那个
② 播 touch_idle24，看谁回 0
③ 判据：目标参数必须满足
   · touch_idle11 期间从 0 → 1（曲线）
   · touch_idle24 期间回 0（靠 change 通道；而该参数在 touch_idle24 是 **const**）
   ⇒ 而 curve_nature 已证：ButtHeart2 在 touch_idle24 是 **const**、BoobHeart 也是 const
     ⇒ **两者都符合**⇒ 必须用"值域 [0,1]"进一步区分：其 real range 必须是 [0,1] 而不是 [0,某大值]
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
CANDS = ['ButtHeart1', 'ButtHeart2', 'BoobHeart', 'KissShow',
         'HeartEyes', 'ShowStar', 'L2dPlusShowStar']


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 14180
    prof = os.path.join(ROOT, '.diag', 's817_%d' % os.getpid())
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
    print('S817 反推 row 40303725 的目标参数')
    print('=' * 96)

    # ① 参数是否存在 + 其 min/max
    print('\n[① 候选参数存在性与值域（跑一遍 min↔max 逼出 range）]')
    print('  ' + str(ev("""(()=>{try{
      const c=window.__l2CoreRef();
      const names=%s;
      const o={};
      for(const n of names){
        const i=c.getParameterIndex(n);
        o[n]=(i>=0)? {idx:i, min:c.getParameterMinimumValue(i),
                      max:c.getParameterMaximumValue(i),
                      def:c.getParameterDefaultValue(i)} : 'NOT_FOUND';
      }
      return JSON.stringify(o);
    }catch(e){return 'EXC:'+e.message;}})()""" % _j.dumps(CANDS), 30))[:1200])

    # ② 播 touch_idle11 逐帧采样，找谁到 1
    print('\n[② 播 touch_idle11（12.5s），逐帧采样候选]')
    R = """(()=>{return new Promise(function(res){
      try{
        const c=window.__l2CoreRef&&window.__l2CoreRef();
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const mm=im&&im.motionManager;
        if(!c||!mm){res(JSON.stringify({err:'no core/mm'}));return;}
        const names=%s;
        const ix={}; for(const n of names){ ix[n]=c.getParameterIndex(n); }
        const rd=function(){ const o={}; for(const n of names){
          const i=ix[n]; o[n]=(i>=0)? +c.getParameterValueByIndex(i).toFixed(4) : null; } return o; };
        const out={trace:[], max:{}, min:{}};
        for(const n of names){ out.max[n]=-1e9; out.min[n]=1e9; }
        try{ mm.startMotion('touch_idle11',0,3); }catch(e){}
        const t0=performance.now();
        const tick=function(){
          const el=Math.round(performance.now()-t0);
          const v=rd();
          out.trace.push({ms:el, v:v});
          for(const n of names){
            const x=v[n];
            if(typeof x==='number'){
              if(x>out.max[n]) out.max[n]=x;
              if(x<out.min[n]) out.min[n]=x;
            }
          }
          if(el<14000 && el < 14000){ requestAnimationFrame(tick); return; }
          res(JSON.stringify(out));
        };
        requestAnimationFrame(tick);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });})()""" % _j.dumps(CANDS)
    raw = ev(R, 60)

    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:300]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])
    print('  采样 %d 帧' % len(d.get('trace') or []))
    mx = d.get('max') or {}
    mn = d.get('min') or {}
    print('\n  %-18s %-10s %-10s %-10s' % ('参数', 'min', 'max', '末值'))
    tr = d.get('trace') or []
    last = (tr[-1].get('v') if tr else {}) or {}
    verdict = []
    for n in CANDS:
        a = mn.get(n)
        b = mx.get(n)
        e = last.get(n)
        mark = ''
        if isinstance(b, (int, float)) and abs(b - 1.0) < 0.05 and \
                isinstance(a, (int, float)) and abs(a) < 0.05:
            mark = '  ★ 0→1 两态'
            verdict.append(n)
        print('  %-18s %-10s %-10s %-10s%s' % (n, a, b, e, mark))

    print('')
    print('=' * 96)
    print('⇒ 判据（三重交叉）')
    print('  ① 值域 range == [0,1]（真源 40303725 的 range=[0,1]）')
    print('  ② touch_idle11 期间 0 → 1（曲线驱动）')
    print('  ③ touch_idle24 是 const（曲线不驱动）⇒ 只能靠 change 归 0')
    print('')
    if verdict:
        print('  ⇒ 本轮实测命中「0→1 两态」的参数: **%s**' % verdict)
        print('     ⇒ 与曲线末值 1 的候选交叉，若唯一 ⇒ **即 40303725 的目标参数**')
    else:
        print('  ⇒ 本轮未观察到 0→1 两态 ⇒ 需扩大采样窗口或换触发方式')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())