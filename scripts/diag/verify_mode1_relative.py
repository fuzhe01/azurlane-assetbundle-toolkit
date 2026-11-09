#!/usr/bin/env python3
"""S824 隔离验证 `mode=1`（相对）是否被当成绝对 —— tianlangxing_5 / touch_drag20。

## 现象（S823b 实测）
```
真源 row 20220406：parameter=touch_drag20  range=[0,12]  mode=1(相对)
  change = [[1, ["touch_idle1",...], **2**], ...]
  期望 = clamp(baseline + 2)
实测（播 touch_idle1）：before=**12** → after=**2**，轨迹 [12, 2, 2, 2, ...]
⇒ 若产品**相对**：12 + 2 = 14 → clamp 到 12 ⇒ 应该还是 12（看不出变化）
⇒ 若产品**绝对**：设为 2 ⇒ **正好等于实测的 2**
⇒ **强烈指向 mode=1 被当成绝对写入了**
```

## 但 `before=12` 本身可疑
```
touch_drag20 的 range=[0,12]，而 before 已经是 12（上限）
⇒ 需确认 12 是不是"动作前"的真实值，而不是上一次触发的残留
⇒ 本脚本做法：
  ① 先播 idle 归位，读 touch_drag20 真实基线
  ② 手动写一个已知中间值（如 5）—— 用 paramExec.put 最高优先级
  ③ 播 touch_idle1，看结果是
     · 7 (=5+2) ⇒ **相对，正确**
     · 2      ⇒ **绝对，错误**
     · 12     ⇒ 被曲线/其它源覆盖
  ④ 阴性对照：写 5 后不播动作，确认不会被别的源立刻改掉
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
MODEL = 'tianlangxing_5'
PARAM = 'touch_drag20'
GROUP = 'touch_idle1'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 14300
    prof = os.path.join(ROOT, '.diag', 's824_%d' % os.getpid())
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
    print('S824 隔离验证 mode=1（相对）语义 —— %s / %s' % (MODEL, PARAM))
    print('=' * 96)

    R = """(()=>{return new Promise(function(res){
      const t=ms=>new Promise(r=>setTimeout(r,ms));
      (async()=>{
      try{
        const c=window.__l2CoreRef&&window.__l2CoreRef();
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
        if(!c||!im||!pe) return res(JSON.stringify({err:'missing'}));
        const PID=%s, G=%s;
        const ix=c.getParameterIndex(PID);
        if(ix<0) return res(JSON.stringify({err:'NOT_FOUND'}));
        const rd=function(){ return +c.getParameterValueByIndex(ix).toFixed(4); };
        const out={min:c.getParameterMinimumValue(ix), max:c.getParameterMaximumValue(ix)};

        /* ① 先播 idle 归位，读真实基线 */
        try{ window.__l2play('idle'); }catch(e){}
        await t(2500);
        out.baseAfterIdle = rd();

        /* ═══ 🔴 S824b 诊断：put(5) 为什么没生效 ═══
           S824 实测：put(PID,5,100) 后值仍是 12
           ⇒ 可能：① pin 层每次 commit 后重写覆盖 ② put 的 prio 不够
             ③ 该参数被 physical/pose 每帧重算 ④ 我读的时机不对
           ⇒ 这里加：读 cells 内容 + actionStatePins 全量 + 多等几拍再看 */
        out.pinsAll = null;
        try{
          const st=window.__actionStatePinsByModel;
          if(st && st[%s]) out.pinsAll = JSON.parse(JSON.stringify(st[%s]));
        }catch(e){}
        pe.put(PID, 5, 100);
        out.cellsAfterPut = null;
        try{ out.cellsAfterPut = pe.cells && pe.cells.has ? pe.cells.has(PID) : null; }catch(e){}
        await t(600);
        out.afterManualPut5 = rd();
        /* 再等 1.5s 看是否被重写 */
        await t(1500);
        out.afterPut5Wait2s = rd();
        out.cellsLater = null;
        try{ out.cellsLater = pe.cells && pe.cells.has ? pe.cells.has(PID) : null; }catch(e){}

        /* ③ 阴性对照：不播动作，看 5 会不会被别的东西改掉 */
        await t(1500);
        out.holdCheck = rd();

        /* ④ 播 touch_idle1，逐帧采样 */
        const cnt0=Number(window.__l2ListenerApplied||0);
        let playRet=null;
        try{ playRet=window.__l2play(G); }catch(e){ playRet='EXC'; }
        out.playRet=playRet;
        out.trace=[];
        const t0=performance.now();
        for(let k=0;k<30;k++){
          out.trace.push({ms:Math.round(performance.now()-t0), v:rd()});
          await t(300);
        }
        out.cntDelta = Number(window.__l2ListenerApplied||0) - cnt0;
        out.after0 = rd();

        /* ═══ 🔴 S825 关键诊断：change 写入时 `cur` 读到什么？ ═══
           ## 假设
           ```
           mode=1 走 v = cur + val（L2949）
           实测得到 2 ⇒ 说明 **cur = 0**（0 + 2 = 2）
           而 idle 曲线把该参数常量化成 12
           ⇒ 根因候选：**_listenerApplyFor 在 play() 里被调用时，
              core 里该参数还是 0**（idle 曲线的 12 尚未写入 / 或该参数在
              touch_idle1 组内不被曲线驱动，只有 idle 组驱动）
           ```
           ## 验证：在 change 被调用的**同一瞬间**读 core 值
           用 __l2ListenerApply 手动调一次，前后各读一次 core
           ⇒ 若调用前 core=0 ⇒ 证明"用 core 当基线"在跨组场景下是错的
              （真源用 parameterTargetValue，那是**目标值**不是渲染值） */
        try{
          /* 先把参数写成已知值 5（用 put 最高优先级） */
          pe.put(PID, 5, 100);
          await t(400);
          out.coreBeforeManualApply = rd();
          const c0=Number(window.__l2ListenerApplied||0);
          /* 手动调通道 1（模拟 play 时那一刻） */
          const rr=window.__l2ListenerApply(1, {actionName:G, idle:null, draw:'', param:null});
          out.manualApplyRet = rr;
          out.manualApplyCntDelta = Number(window.__l2ListenerApplied||0) - c0;
          await t(300);
          out.coreAfterManualApply = rd();
          out.manualApplyVerdict = 'coreBefore='+out.coreBeforeManualApply
             +' +2 => expect '+(Number(out.coreBeforeManualApply)+2)
             +' actual='+out.coreAfterManualApply;
        }catch(e){ out.manualApplyErr=String(e&&e.message||e); }

        /* ⑤ 再读该参数的 pin 情况（若有） */
        try{
          const pins=(window.__costumePinsByModel||{})[%s]||{};
          out.pinned = (pins[PID]!==undefined) ? pins[PID] : null;
        }catch(e){ out.pinned='ERR'; }
        try{
          const st=window.__actionStatePinsByModel;
          out.actionPin = (st && st[%s] && st[%s][PID]!==undefined) ? st[%s][PID] : null;
        }catch(e){}
        res(JSON.stringify(out));
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
      })();
    });})()""" % (_j.dumps(PARAM), _j.dumps(GROUP),
                  _j.dumps(MODEL), _j.dumps(MODEL), _j.dumps(MODEL), _j.dumps(MODEL),
                  _j.dumps(MODEL), _j.dumps(MODEL))

    raw = ev(R, 120)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:400]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])

    print('\n[① 参数值域] min=%s max=%s' % (d.get('min'), d.get('max')))
    print('[② 播 idle 后基线]      = %s' % d.get('baseAfterIdle'))
    print('[③ 手动 put 5 之后]     = %s   ★ 用来建立已知中间值'
          % d.get('afterManualPut5'))
    print('[④ 阴性对照 hold 1.5s]  = %s   （若≠5 ⇒ 5 会被别的源改掉）'
          % d.get('holdCheck'))
    print('[⑤ 播 %s 后]  cntDelta=%s  playRet=%r  末尾=%s'
          % (GROUP, d.get('cntDelta'), d.get('playRet'), d.get('after0')))
    tr = d.get('trace') or []
    if tr:
        span = max(1, len(tr) // 12)
        print('     轨迹(抽12): %s' % [x.get('v') for x in tr[::span]][:14])
    print('[⑥ pin] costumePinned=%s  actionPin=%s'
          % (d.get('pinned'), d.get('actionPin')))

    print('')
    print('=' * 96)
    print('⇒ 判定（关键：基线设成 5 后，相对 +2 应得 7）')
    base = d.get('afterManualPut5')
    hold = d.get('holdCheck')
    vs = [x.get('v') for x in tr if x.get('v') is not None]
    print('  · 基线(手动写) = %s   hold = %s' % (base, hold))
    if vs:
        print('  · 播后轨迹 min=%s max=%s 末=%s' % (min(vs), max(vs), vs[-1]))
    print('')
    if not isinstance(base, (int, float)):
        print('  ⇒ 探针失败：拿不到基线')
    elif abs(float(hold) - float(base)) > 0.5:
        print('  ⇒ ⚠️ 手动写的值被别的源改掉了（hold=%s ≠ %s）⇒ 该实验不成立' % (hold, base))
    elif vs:
        hit7 = any(abs(v - 7) < 0.3 for v in vs)
        hit2 = any(abs(v - 2) < 0.3 for v in vs)
        if hit7:
            print('  ⇒ ✅ **相对语义正确**：基线 5 + 2 = 7 出现过')
            print('     ⇒ 那么 S823 里 before=12 → 2 的成因需另查（可能基线不是 12）')
        elif hit2:
            print('  ⇒ ❌ **mode=1 被当成绝对写入了**：基线 5 仍得到 2（应为 7）')
            print('     ⇒ 这是**真产品缺陷**（相对/绝对语义错）')
        else:
            print('  ⇒ ⚠️ 既没出现 7 也没出现 2 ⇒ 被曲线/其它源覆盖，或写到别处')
            print('     轨迹: %s' % vs[:16])
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())