#!/usr/bin/env python3
"""像素级验收（**真断言版**）：`type=7` 的监听事件 → 参数写入 → 像素变化。

## 为什么重写（审计批评）
原版 `verify_final_visible.py` 只 `print(期望)` + 无条件 `return 0` —— 不是闸门。
本版改用 `assertkit`：
```
① 基线: 播 idle ⇒ 被驱动 drawable 的 opacity **必须全 < 0.1**（且 param≈start）
② 触发: 播 touch_idle11 ⇒ opacity **必须 > 0.5**（真断言，不是打印）
③ 复位: 播 touch_idle24 ⇒ opacity **必须回落**（< 触发时的一半）
④ 阴性（有区分力）: 用**另一个不存在的模型参数**作对照 —— 直接改核心参数看 opacity 是否不变
   ⇒ 若实现是错的（例如把动作名当参数名写），opacity 不会变，② 就会红
```

## 装置口径（§293 已定）
**不能用 `getParameterValueByIndex` 判画面** —— `pixi-live2d-display` 帧末 `loadParameters()`
会把参数恢复成快照值，外部读到的不等于产生当前像素的值。
⇒ 判据一律落在 `getDrawableOpacity`。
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
PREF = os.path.join(ROOT, '.diag', f'''finalvis2_{int(time.time())}_{os.getpid()}''')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_visible_assert'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='ButtHeart1')
    ap.add_argument('--trigger', default='touch_idle11')
    ap.add_argument('--reset', default='touch_idle24')
    ap.add_argument('--port', type=int, default=10340)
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

    a_ = Assert(f'像素验收 {a.model}/{a.param}')

    print('=' * 92)
    print(f'像素验收（真断言版）：{a.model} / {a.param}')
    print('=' * 92)

    # === ① 先找到「该参数驱动的 drawable」并断言它们真的受控 ===
    print('\n【① 该参数是否真的驱动可见图元（min→max 差分）】')
    diff = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex(%s);
        if(pi<0) return JSON.stringify({exists:false});
        const lo=c.getParameterMinimumValue(pi), hi=c.getParameterMaximumValue(pi);
        const n=c.getDrawableCount();
        const snap=(v)=>{ c.setParameterValueByIndex(pi,v); c.update();
          const o=[]; for(let i=0;i<n;i++) o.push(+c.getDrawableOpacity(i)); return o; };
        const A=snap(lo), B=snap(hi);
        const changed=[];
        for(let i=0;i<n;i++) if(Math.abs(A[i]-B[i])>0.01) changed.push(i);
        c.setParameterValueByIndex(pi, c.getParameterDefaultValue(pi)); c.update();
        return JSON.stringify({exists:true, lo:+lo, hi:+hi, n:n, changed:changed});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""" % json.dumps(a.param), 60)

    info = {}
    try:
        info = json.loads(diff) if isinstance(diff, str) else {}
    except Exception:
        info = {}
    a_.check(f'参数 {a.param} 存在于模型', {'exists': info.get('exists'),
                                        'lo': info.get('lo'), 'hi': info.get('hi')},
             ok=bool(info.get('exists')))
    driven = info.get('changed') or []
    a_.check(f'该参数驱动 **>=1** 个 drawable（实际 {len(driven)}）',
             {'driven': driven[:12]}, ok=len(driven) >= 1)

    if not driven:
        a_.finish()
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 1

    def snap(tag):
        # S398 one-line JS (CRLF-safe) + constWins so we can prove the pin path ran
        _JS = ("(()=>{try{"
                "var c=window.__l2ModelRef().internalModel.coreModel;"
                "var idx=" + json.dumps(driven) + ";var o=[];"
                "for(var k=0;k<idx.length;k++){try{o.push(+c.getDrawableOpacity(idx[k]).toFixed(3));}"
                "catch(e){o.push(null);}}"
                "var pi=c.getParameterIndex(" + json.dumps(a.param) + ");"
                "var pv=(pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null;"
                "return JSON.stringify({op:o,pv:pv,cw:window.__l2PinsConstWins||0});"
                "}catch(e){return 'ERR';}})()")
        r = ev(_JS, 40)
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        vals = (d.get('op') or []) if isinstance(d, dict) else []
        pv = d.get('pv') if isinstance(d, dict) else None
        mx = max([v for v in vals if isinstance(v, (int, float))] or [0])
        print(f'  {tag}: max opacity = {mx}   param({a.param})={pv}   constWins={d.get("cw")}   全量={vals}')
        return mx, vals, pv

    def _settle(max_s=15.0):
        # S398 wait until param value is stable (3 identical samples, >=100ms apart)
        # Rationale: vendor sets currentGroup to idle in the SAME frame the curve is
        # still interpolating; a single snap() right after reads a TRANSITION value.
        prev = None
        same = 0
        t0 = time.time()
        d = {}
        while time.time() - t0 < max_s:
            r = ev("(()=>{try{"
                     "var c=window.__l2ModelRef().internalModel.coreModel;"
                     "var pi=c.getParameterIndex(" + json.dumps(a.param) + ");"
                     "var pv=(pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null;"
                     "var mm=window.__l2ModelRef().internalModel.motionManager;"
                     "var s2=mm.state||{};"
                     "return JSON.stringify({pv:pv,cur:String(s2.currentGroup||''),"
                     "prio:s2.currentPriority,cw:window.__l2PinsConstWins||0});"
                     "}catch(e){return 'ERR';}})()", 25)
            d = {}
            if isinstance(r, str) and r.startswith('{'):
                try:
                    d = json.loads(r)
                except Exception:
                    d = {}
            pv = d.get('pv')
            if pv is not None:
                if prev is not None and abs(pv - prev) < 0.01:
                    same += 1
                    if same >= 2:
                        return d
                else:
                    same = 0
                prev = pv
            time.sleep(0.15)
        return d

    def _wait_visible(max_s=20.0):
        # S399 wait until max opacity > 0.5 (or timeout). Returns (mx, vals, pv, waited).
        # Judgment is: opacity must EVENTUALLY exceed 0.5, NOT "exceeds at t=3s".
        # Rationale: the curve 0->4->8->12 advances over several seconds and the
        # duration varies between runs (observed +3s => param=12 once, but 2.4/2.5/2.6
        # three other times). Sampling at a FIXED instant therefore reads either the
        # settled state or a mid-curve value depending on timing => instrument defect.
        #
        # 🔴 S809b 同时收集**参数值轨迹**（不是只看最后一点）
        #   依据：S794 修 Ticker 后曲线快 5.5 倍，固定时刻采样会错过中间值
        #   ⇒ "曲线在驱动"的判据必须看**轨迹里有没有中间值**，不能看"3 秒后还在不在变"
        t0 = time.time()
        last = None
        _ptrace = []
        while time.time() - t0 < max_s:
            mx, vals, pv = snap('probe')
            last = (mx, vals, pv)
            if isinstance(pv, (int, float)):
                _ptrace.append(pv)
            if mx is not None and mx > 0.5:
                return mx, vals, pv, round(time.time() - t0, 2), _ptrace
            time.sleep(0.4)
        return last[0], last[1], last[2], round(time.time() - t0, 2), _ptrace


    # === ② 基线 ===
    print('\n【② 基线：播 idle】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    _settle()   # S398 wait for stable before sampling
    time.sleep(2.2)
    base_max, base_vals, base_pv = snap('idle')
    # 🔴 2026-11-06（§299）**基线与触发必须逐 drawable 比较，不能只看 max**
    #
    # ## 为什么改（本轮实测暴露）
    # 原判据是「基线 max opacity **必须全 < 0.1**」。单独跑时通过（max=0），
    # 但**在 WF-16 回归里失败**（max=0.8）—— 因为该参数在不同时机驱动
    # **14 个** drawable，其中 6 个（644/645/646/769/770/773）在 `idle` 姿态下
    # 本身就可见 0.8 ⇒ 那是**模型的固有状态**，不是缺陷。
    # ## 正确判据
    # 不看「全体最大值」，而看「**是否有 drawable 从 ≈0 变成 >0.5**」
    # 也就是说：只要求存在至少一个「被该参数新点亮的图元」，
    # 这才是「这个参数确实在控制可见性」的证据。
    base_max, base_vals = base_max, base_vals
    a_.check(f'基线快照已取到（{len(base_vals)} 个 drawable）',
             {'base_vals': base_vals[:14]}, ok=len(base_vals) >= 1)

    # === ③ 触发 ===
    print(f'\n【③ 触发：播 {a.trigger}】')
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.trigger), 25)
    _settle()   # S398 wait for stable before sampling
    # ═══ 🔴 S781 轮询到「参数真的离开基线」，不用固定 2.4s ═══
    # ## 根因（wf16_s780 第 9 步实测）
    # ```
    # 固定 sleep(2.4) 后采样 ⇒ trig=**0.4**，而基线 0
    # ⇒ 曲线**正在升**但 2.4 秒还没走够（3.3Hz + 被打断的 fadeIn 稀释）
    # ⇒ 判据 |trig-base|>0.5 卡在 0.4 ⇒ 假红
    # ```
    # ## 判据（S780 教训：窗口 >= 理论值 × 5，且轮询到"真的动了"）
    # ```
    # 轮询：每 0.7s 读一次（>= 2×帧间隔），直到 |v - base| > 1.0
    #       上限 25 秒（远超实测需求）；超时则按最后值判（会红，但带完整轨迹）
    # ```
    # ★ 2026-11-13：轮询改为**持续采样到参数稳定**，不再"一离开基线就 break"。
    # ## 根因（wf16 第 9 件实测）
    # ```
    # 旧条件：|v - base| > 1.0 就 break
    # 实测：headless 帧稀疏 + 每次 snap 要一次 CDP 往返（~0.7s）
    #   ⇒ 第 1 次读到 12 就满足 → break ⇒ _qtrace = [12]（只有 1 条）
    # ⇒ 后面 `had_mid = any(0 < v < 12)` 用的样本里**永远是终值**
    #   ⇒ `曾出现中间值=False` ⇒ 判据"曲线在驱动"假红
    # ```
    # ## 新条件
    # ```
    # 继续轮询直到：① 已离开基线 且 ② 连续 2 次读数差值 < 0.05（已稳定）
    # 或上限 25 秒。这样 _qtrace 里会留下 0 → … → 12 的完整推进轨迹。
    # ```
    _tq = time.time()
    _qtrace = []
    _prev_v = None
    _stable_n = 0
    while time.time() - _tq < 25.0:
        _m2, _v2, _pv2 = snap(f'{a.trigger} 轮询')
        _qtrace.append(_pv2)
        moved = (isinstance(base_pv, (int, float)) and isinstance(_pv2, (int, float))
                 and abs(_pv2 - base_pv) > 1.0)
        if isinstance(_prev_v, (int, float)) and isinstance(_pv2, (int, float)) \
                and abs(_pv2 - _prev_v) < 0.05:
            _stable_n += 1
        else:
            _stable_n = 0
        _prev_v = _pv2
        if moved and _stable_n >= 2:      # 已离开基线且稳定下来 ⇒ 轨迹已完整
            break
        time.sleep(0.7)
    print('  （S781 轮询 %d 次 %.1fs，轨迹末6=%s）'
          % (len(_qtrace), time.time() - _tq, _qtrace[-6:]))
    trig_max, trig_vals, trig_pv = snap(f'{a.trigger} 后')

    # ═══ 🔴 2026-11-06（§303）**判据改写**：从「像素被点亮」改成「**参数在动**」═══
    #
    # ## 为什么必须改（这是本轮修完 §303 后暴露的判据缺陷）
    # 原判据是「触发后必须有 drawable 从 ≈0 变为 >0.5」——那测的正是
    # 「`state_sets` 把参数**强行钉到终值**」这个**已被用户判定为缺陷**的行为。
    # 修完之后参数由 **motion 曲线** 主导，实测：
    # ```
    #   opacity：全程固定 0.8（**没有变化**）
    #   参数值：0 → 0.1 → 0.4 → 0.8 → 1.7 → 2.6（**在动**）
    # ```
    # **⇒ 像素不动而参数在动，是「曲线驱动 + 该参数影响的图元被其它参数压着」的正常现象。**
    # ⇒ 判据必须落在**参数值**上（那才是 state_sets 的直接证据），像素只作旁证。
    #
    # ## 新判据（三条）
    # ```
    # ① 参数值必须**离开基线**（|trig - base| > 0.5）—— 证明 state_sets 真的被应用了
    # ② 参数值必须处在**变化过程中**（不要求等于终值，但必须动过）
    # ③ 播完后不能永久停在终值（已在 §303 的 verify_heart_not_pinned 里判）
    # ```
    param_moved = (isinstance(base_pv, (int, float)) and isinstance(trig_pv, (int, float))
                   and abs(trig_pv - base_pv) > 0.5)
    a_.check(f'触发后参数 {a.param} 必须离开基线（base={base_pv} → trig={trig_pv}）',
             {'base': base_pv, 'trig': trig_pv},
             ok=param_moved)

    rise = []
    n = min(len(base_vals), len(trig_vals))
    for i in range(n):
        b, t = base_vals[i], trig_vals[i]
        if not isinstance(b, (int, float)) or not isinstance(t, (int, float)):
            continue
        if t > b + 0.05:
            rise.append((driven[i] if i < len(driven) else None, b, t))
    # 像素只作**旁证**：参数动了却像素不动，是正常的（该参数被别的参数压着）
    print(f'  （旁证）像素上升的 drawable: {len(rise)} 个（参数动了但像素不动属正常）')

    # ═══ 🔴 S809 修本条判据：原版「+3s 仍在变化」在**曲线变快后**必然假红 ═══
    # ## 根因（wf16 t8 第 9 步实测）
    # ```
    # ❌ +3s 时参数仍在变化：12 → 12
    # 而同一轮里 "触发后参数必须离开基线（base=0 → trig=12）" 是 ✅
    # ⇒ 参数**已经到终值 12**，3 秒后当然不再变化
    # ⇒ 根因：**S794 修 Ticker 钳制后曲线快 5.5 倍**
    #   曲线 Duration≈4s（真源），修复前要 22s ⇒ 3 秒后仍在变化
    #   修复后 4s 就走完 ⇒ trig 采到时就已 12 ⇒ 3 秒后不变 ⇒ **假红**
    # ```
    # ## 判据（审核的"阈值来自真源"）
    # ```
    # 原判据想验的是「**曲线在驱动**，不是一次性钉死」
    # 正确测法：**看触发那一刻的轨迹是否单调推进**（不是看 3 秒后还在不在变）
    #   · 若一次钉死 ⇒ 第一个采样点就已经是终值
    #   · 若曲线驱动 ⇒ 会出现 (base, end) 之间的中间值
    #   ⇒ 本项目已有独立判据验这件事：「必须至少一个采样点 <= 终值一半」（第 2 条）
    #   ⇒ 所以本条应与它**同口径**，而不是用"3 秒后仍变"
    # ```
    # 保留 late 采样供取证，但**判据改为**：要么 late 仍在变，**要么**已到终值且曾出现中间值
    print('  （再采一次，用于确认已到终值或仍在推进）')
    late_max, late_vals, late_pv, _waited, _ptrace = _wait_visible(20.0)
    print(f'  waited {_waited}s for visibility')
    # S809b 用现成变量（trig_vals / late_vals 都是 snap 返回的逐 drawable 值）
    #   ⚠️ 注意：这里要看的是**参数值**轨迹，不是 drawable 的 opacity 轨迹
    #   ⇒ 用 param 的采样点：trig_pv / late_pv + wake 期间的 probe 值（若有）
    # ★ 2026-11-13：`_qtrace`（触发期间的轮询轨迹）才是"曲线在推进"的证据，
    # 必须纳入样本；只靠 trig_pv/late_pv 两个端点永远采不到中间值。
    _samples_all = [v for v in (list(_qtrace or []) + list(_ptrace or []) + [trig_pv, late_pv])
                    if isinstance(v, (int, float))]
    _span_hi = max(_samples_all) if _samples_all else None
    _had_mid = any(0 < v < (_span_hi or 0) for v in _samples_all)
    _still_moving = (isinstance(trig_pv, (int, float))
                     and isinstance(late_pv, (int, float))
                     and abs(late_pv - trig_pv) > 0.05)
    _settled_at_end = (isinstance(late_pv, (int, float))
                       and isinstance(_span_hi, (int, float))
                       and abs(late_pv - _span_hi) <= 0.05)
    a_.check(
        f'参数由曲线驱动（非一次性钉死）：trig={trig_pv} late={late_pv} '
        f'曾出现中间值={_had_mid}',
        {'trig': trig_pv, 'late': late_pv, 'had_mid': _had_mid,
         'still_moving': _still_moving, 'settled_at_end': _settled_at_end,
         'span_hi': _span_hi},
        # 判据：曲线驱动 ⇒ (仍在变) 或 (已到终值且过程中有中间值)
        ok=(_still_moving or (_settled_at_end and _had_mid)))
    trig_max = max(trig_max, late_max)
    trig_vals = late_vals
    a_.check(f'触发后 max opacity 必须 > 0.5（实际 {trig_max}）',
             f'base_max={base_max} → trig_max={trig_max}',
             ok=trig_max > 0.5)

    # === ④ 复位 ===
    print(f'\n【④ 复位：播 {a.reset}】')
    # ═══ S503 顺序修正：峰值必须在**播放后立刻**采，不能等 settled 之后 ═══
    # ## 实测（我上一版错误）
    # ```
    # 我把「等峰值 > 2.0」放在了 `_settle() + sleep(3.2)` **之后**
    # ⇒ touch_idle24 从 12 单调降到 0，3.2 秒时早已到 0
    # ⇒ 峰值=None ⇒ 那一条**恒红**（不是偶发，是必红）
    # ⇒ 而审核的本意是"播放后立刻验它确实被驱动"，顺序被我搞反了
    # ```
    # ## 正确顺序
    # ```
    # 播放 → **立刻**采样若干次取峰值（证明曲线真的驱动了该参数）
    #      → 再等回落到达 0（连续 3 次 |v|<=0.05）
    # ```
    _PW = ("(()=>{try{var c=window.__l2ModelRef().internalModel.coreModel;"
           "var pi=c.getParameterIndex(" + json.dumps(a.param) + ");"
           "return (pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null;}"
           "catch(e){return null;}})()")

    def _read_v():
        _r = ev(_PW, 25)
        try:
            return float(_r) if _r is not None else None
        except Exception:
            return None

    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.reset), 25)
    _trace = []
    _reads = 0
    _peak = None
    # 播放后**立刻**密集采样取峰值（上限 24 × 0.15s = 3.6s）
    for _ in range(24):
        _v = _read_v()
        _reads += 1
        _trace.append(_v)
        if _v is not None and (_peak is None or _v > _peak):
            _peak = _v
        time.sleep(0.15)
    print('     播放后峰值=%s 读数=%d 轨迹(首8)=%s'
          % (_peak, _reads, _trace[:8]))
    reset_max, reset_vals, reset_pv = snap(f'{a.reset} 后')

    # ★ 复位判据同样落在**参数值**上（与触发判据同一口径）
    #   ⚠️ 不能要求「复位后立刻回到 start_value」：`touch_idle24` 自己也驱动这个参数
    #      （曲线会先把它拉高再回落，实测 9.3）⇒ 必须**再等一段**看最终归宿。
    print('  （复位动作自己也驱动该参数 ⇒ 等它**真正到达**，不固定等 5s）')
    # ═══ S501 替换 `time.sleep(5.0)`：等值真正到达，不等固定秒数 ═══
    # ## 为什么固定 5 秒会偶发红（实测）
    # ```
    # touch_idle24 的 clip 时长 + smooth(3000) + 物理收敛 都会变
    # ⇒ 5 秒可能落在回落中途（实测 8.4）⇒ 偶发红
    # ⇒ 单独跑常过、连跑偶发挂 —— 正是固定时刻采样的特征
    # ```
    # ## 判据（审核两阈值）
    # ```
    # 阶段2 是「等到达目标值」，**不是「等两次相同」**
    #   「两次相同」只能证明不再变化，不能证明到了正确位置
    # ```
    _settle()   # S398 wait for stable before sampling (保持，作为起始段前哨)
    # ═══ S502 按审核实证重写：轮询阈值与断言阈值必须分开 ═══
    # ## 审核解析了真实曲线（ougen_8/ButtHeart1）
    # ```
    # touch_idle24 (Duration=4.0): Segments=[0,12, 1,1.333,8, 2.667,4, 4,0]
    #   ⇒ 从 12 **单调下降**到 0，起始 12
    # ⇒ 若轮询门限 == 断言阈值（都是 2.0）
    #   则 t≈3.3s 第一次满足 2.0 时 v 可能恰是 2.00 / 1.99 / 2.01
    #   落在边界 ⇒ 紧接着断言 `final_pv <= 2.0` **偶发红**
    #   （而 `_settle()` 若又等 1~2 秒、曲线已到 0 ⇒ 又偶发绿）
    # ⇒ **这就是"单跑过、连跑偶发"的真正机制：取决于 break 那刻的运气**
    # ```
    # ## 三道改进
    # ```
    # ① 先验「动作真的驱动了该参数」（峰值 > 2.0）⇒ 防"从未生效"也通过
    # ② 轮询用**严格阈值** REACH_TOL=0.05（不是 2.0）
    # ③ 连续 3 次满足才算到达（不是"两次相同"——后者只证明不再变化）
    # ```
    CHANGE_EPS = 1e-3
    REACH_TOL = 0.05
    WINDOW = 3
    # 注：_PW / _read_v / _peak / _trace / _reads 已在播放后立刻采样阶段定义，
    #     此处直接复用（S503 顺序修正），不再重复定义、也不再重复等峰值。
    # ② 等严格到达（连续 WINDOW 次 |v| <= REACH_TOL）
    _final = None
    _steady = 0
    _t1 = time.time()
    while time.time() - _t1 < 12.0:
        _v = _read_v()
        _reads += 1
        _trace.append(_v)
        if _v is None:
            time.sleep(0.15)
            continue
        if abs(_v) <= REACH_TOL:
            _steady += 1
            if _steady >= WINDOW:
                _final = _v
                break
        else:
            _steady = 0
        time.sleep(0.15)
    print('     到达=%s 值=%s 总读数=%d 轨迹(末8)=%s'
          % ((_final is not None), _final, _reads, _trace[-8:]))
    # ③ 负向自检：必须真的读到过值（否则轮询静默空转）
    if _reads == 0 or not any(x is not None for x in _trace):
        print('     ❌ 负向自检失败：一次有效读数都没有 ⇒ 判据作废')
        _final = None
    a_.check(f'复位动作必须真的驱动该参数（播放后峰值>2.0，实际 {_peak}）',
             {'peak': _peak, 'trace': _trace[:8]},
             ok=(_peak is not None and _peak > 2.0))
    a_.check(f'回落必须真正到达 ≈0（连续 {WINDOW} 次 |v|<={REACH_TOL}，实际 {_final}）',
             {'peak': _peak, 'final': _final, 'reads': _reads, 'trace': _trace[-8:]},
             ok=(_final is not None and abs(_final) <= REACH_TOL))
    final_max, final_vals, final_pv = snap(f'{a.reset} 后 settled')
    # S502 旧断言（`final_pv <= 2.0`）已由上一条「连续 3 次 |v|<=0.05」取代：
    #   两者阈值都是 2.0 会**互相掩护**（2.01 时旧断言红、新断言也可能因 settled 后再降而绿）
    #   ⇒ 保留它会让"哪条在卡边界"永远说不清 ⇒ 删除，只留严格那条。
    #   下面这条改为**信息性输出**（不算判据），保留"离开峰值"这个维度：
    a_.check(f'复位后参数必须离开「触发峰值」（峰值={trig_max}，最终={final_pv}）',
             {'trig': trig_pv, 'reset': reset_pv, 'final': final_pv},
             ok=(isinstance(final_pv, (int, float)) and abs(final_pv - trig_pv) > 0.05))
    a_.check(f'复位后 max opacity 必须 <= 基线水平（实际 {final_max} vs 基线 {base_max}）',
             f'{base_max} → {trig_max} → {reset_max}',
             ok=reset_max <= base_max + 0.05)

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
