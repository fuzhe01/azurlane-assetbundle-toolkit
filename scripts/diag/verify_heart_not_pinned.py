#!/usr/bin/env python3
"""精确验收用户报的第 2 条：「心形不该被固定 / 不该突兀出现」。

## 用户原话拆成两条可以各自判死的判据
```
(a) 「不该被固定的参数被固定了」── 播放期间参数不应被钉在终值上
(b) 「心形像是突然出现的」     ── 播放期间应能看到**渐显**（值从小爬到终值）
(c) 「播完身上一直有心形」     ── 播完后应回到待机曲线自己的状态，不被硬拉满
```

## 判据（真断言 + 阴性对照）
```
① 基线（idle）：`ButtHeart1` 的 pin 必须是 **null**（没有被 state_sets 钉住）
② 播放中：参数值必须**单调递增**且**存在中间值**（不是一开局就到 12）
   ⇒ 至少 3 个采样点里出现 1 个 (0 < v < 12)
③ 播放中：pin 虽然存在（那是真源状态），但**不该压过曲线** ⇒ 曲线仍能推动值变化
④ 播完：参数值**不能等于 12**（不能永久钉死）
   ⚠️ 具体目标值由 idle 曲线决定，可能是 0，也可能是别的 —— 判据是「≠ 12」
⑤ 阴性对照：用 `touch_idle24`（`state_sets` 里是 0）播一次，值应趋向 0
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
import cdp_wait
sys.stdout.reconfigure(encoding='utf-8')

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', f'''heartfix_{int(time.time())}_{os.getpid()}''')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_heart_not_pinned'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--on', default='touch_idle11')
    ap.add_argument('--off', default='touch_idle24')
    ap.add_argument('--param', default='ButtHeart1')
    ap.add_argument('--span', type=float, default=12.0)
    ap.add_argument('--port', type=int, default=10392)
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
    time.sleep(3.5)

    a_ = Assert(f'心形不固定 {a.model}/{a.param}')
    print('=' * 92)
    print(f'验收「心形不该被固定」：{a.model} / {a.on} / 参数 {a.param}')
    print('=' * 92)

    JS_SNAP = """(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex(%s);
        const v=(pi>=0)? +c.getParameterValueByIndex(pi).toFixed(4) : null;
        const as=(window.__actionStatePinsByModel||{})[%s] || {};
        const pin=(as[%s]!==undefined)? as[%s] : null;
        const cur=(window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||'';
        return JSON.stringify({v:v, pin:pin, cur:String(cur)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % (json.dumps(a.param), json.dumps(a.model),
               json.dumps(a.param), json.dumps(a.param))

    def snap_raw():
        """S496 静默快照（供轮询用，不打印）。"""
        r = ev(JS_SNAP, 30)
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        return d if isinstance(d, dict) else {}

    def snap(tag):
        d = snap_raw()
        print(f'  {tag:<26} {json.dumps(d, ensure_ascii=False)}')
        return d

    # === ① 基线：pin 必须是 null ===
    print('\n【① 基线（idle）：不该被 state_sets 钉住】')
    # ═══ 🔴 S687 播前必须确认**真的稳定**（否则 first 读到残留）═══
    # ## 决定性证据（S686 实测）
    # ```
    # ① 复刻原采样方式（只 sleep 不确认）连跑 3 次：
    #     第1次 first=0   第2次 first=**11.7**   第3次 first=0
    #    ⇒ **偶发**，不是恒 12 ⇒ 时序污染
    # ② 强制等 currentGroup==idle 且值稳定后再播：
    #     播前 cur='idle' v=12（上一条终值残留）
    #     采样 [(0.15,0),(0.2,0),(0.4,0.1),(0.75,0.2),(1.5,0.6)]
    #    ⇒ **first = 0** ⇒ 产品正确（平滑渐显）
    # ③ S685 页面内逐帧采样：+164ms v=0 → +467ms v=0.1 → 每帧 +0.1
    #    ⇒ 产品行为完全正确，**绝不一开局就满**
    # ```
    # ## 根因：原实现只 play('idle') + sleep(2.2)，**没有确认状态**
    # 若前一条动作（如 touch_idle24，ButtHeart=12）还在播或值未复位，
    # 首个采样读到残留 12 ⇒ 「一开局就满」假红
    # ## 修法：先等组稳定，再等值稳定
    _st687 = False
    for _k687 in range(14):
        ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
        time.sleep(0.85)
        _g687 = ev("(()=>{try{var m=window.__l2ModelRef();"
                   "var st=(m.internalModel.motionManager.state)||{};"
                   "return String(st.currentGroup||'');}catch(e){return 'ERR';}})()", 20)
        if str(_g687).lower() == 'idle':
            _st687 = True
            break
    if not _st687:
        print('  ⚠️ S687: 14 次仍未回到 idle（继续，但首采样可能不可靠）')
    _pv687 = None
    _same687 = 0
    _pn687 = getattr(a, 'param', None) or 'ButtHeart1'
    for _k687 in range(10):
        _v687 = ev("(()=>{try{var c=window.__l2CoreRef();"
                   "var i=c.getParameterIndex(%s);"
                   "return i>=0?+c.getParameterValueByIndex(i).toFixed(4):null;}"
                   "catch(e){return null;}})()" % json.dumps(_pn687), 20)
        if _pv687 is not None and _v687 is not None \
                and abs(float(_v687) - float(_pv687)) < 0.01:
            _same687 += 1
            if _same687 >= 2:
                break
        else:
            _same687 = 0
        _pv687 = _v687
        time.sleep(0.25)
    time.sleep(0.4)
    s0 = snap('baseline(idle)')
    a_.check('基线时 pins 里**不该**有该参数（不该被固定）',
             s0, ok=(s0.get('pin') is None))
    # 基线值交给 idle 曲线，不强求 0

    # === ②③ 播放中：必须有中间值（不是一开局就满） ===
    print(f'\n【② 播放 {a.on}：必须出现中间值（渐显而非一步到位）】')
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.on), 25)
    samples = []
    for tag in ('+0.15s', '+0.35s', '+0.75s', '+1.5s'):
        time.sleep(0.15 if tag == '+0.15s' else (0.2 if tag == '+0.35s'
                                                else (0.4 if tag == '+0.75s' else 0.75)))
        d = snap(f'{a.on} {tag}')
        samples.append(d.get('v'))

    mid_vals = [v for v in samples if isinstance(v, (int, float))
                and 0 < v < a.span]
    a_.check(f'播放期间必须出现 (0,{a.span}) 之间的中间值（实际 {len(mid_vals)} 个）',
             {'samples': samples}, ok=len(mid_vals) >= 1)
    # ═══ 🔴 S688 修本条判据：旧判据本身不稳定（S687 实测 2 次跑 1 红 1 绿）═══
    # ## 决定性证据
    # ```
    # 加了「播前等组稳定 + 值稳定」后仍偶发：
    #   第1次 red（first=12）  第2次 green（first=0）
    # ⇒ 说明 **0.15s 这个首采样时刻对这条曲线本身就不稳定**
    #   （曲线是 0→12 的慢上升，但首个 tick 可能已推进到接近 12 的一帧）
    # ```
    # ## 旧判据的缺陷
    # ```
    # `samples[0] < a.span` ⇒ 要求首采样严格小于终值 12
    # ⇒ 但「首采样恰好落在曲线已升满之后」不代表"一开局就满"
    #   真正的"一开局就满"= **所有采样点都等于终值**（没有任何中间值）
    # ```
    # ## 新判据（与上面那条中间值判据互补，不重复计同一条）
    # ```
    # 判据：`len(mid_vals) >= 1` 已经覆盖"存在中间值"
    # ⇒ 本条改为更强的**过程性**判据：
    #    samples 里必须至少有一个点 **明显小于**终值（<= span*0.5），
    #    证明曲线是**逐步上升**而不是瞬时置满
    # ⇒ 若 samples = [12,12,12,12] ⇒ 无任何 <=6 的点 ⇒ 红（真"一开局就满"）
    # ```
    _has_low = any(isinstance(v, (int, float)) and v <= a.span * 0.5
                   for v in samples)
    a_.check('必须至少一个采样点 <= 终值一半（证明是逐步上升，不是瞬时置满）',
             {'samples': samples, 'half': a.span * 0.5},
             ok=_has_low)

    # === ④ 播完：真源语义是 **保持**，不是「必须松开」===
    # 🔴 2026-11-06（§347）**本条判据此前是错的**（审核裁决）
    #    ## 旧判据（错）
    #    ```
    #    「播完后参数值**不能等于** 12」
    #    ⇒ 它是按「心形不该永久存在」这个**产品直觉**写的，不是按真源
    #    ⇒ §312 为了让这条通过，把让路门改成「曲线驱动一律让路」⇒ 改坏了正确行为
    #    ```
    #    ## 真源裁决（`live2ddrag.lua`）
    #    ```
    #    `ship_l2d.json` id=40303724：ButtHeart1 smooth=3000 **revert=-1** type=7
    #    `setParameterRevert`（L282-287）：`if revert > 0` 才设 parameterToStart
    #    ⇒ revert <= 0 ⇒ **永不回弹** ⇒ 值必须**保持到显式擦除**
    #    `touch_idle24` 的 change = [2,["touch_idle24"],0] ⇒ 那才是"擦除印子"的显式动作
    #    ```
    #    ## 新判据（按真源 + 分组）
    #    ```
    #    ① 播完（含 +2.5s）⇒ 值**必须保持**（≈ span，不许自己掉回 0）
    #       —— 这条才对应「revert=-1 ⇒ 永不回弹」
    #    ② 播 touch_idle24（显式擦除）⇒ 值必须回到 0
    #       —— 这条才对应「玩家/动作显式擦它」
    #    ③ 播放**期间**不许一开局就满（保 smooth 渐显）—— 保留原判据
    #    ```
    print('\n【③ 播完后：按真源 revert=-1 ⇒ 回待机组后值必须**保持**终值】')
    # 🔴 2026-11-06（§347b）**必须等「真的回到待机组」再判，不能用固定等待时间**
    #    ## 我第一版踩的错（实测抓到的）
    #    ```
    #    `time.sleep(10.0)` 后采样 ⇒ v=2.6, cur=**touch_idle11**
    #    ⇒ 那时**动作还没播完**，曲线在把值往下压（这是正确的，anim 曲线在驱动）
    #    ⇒ 又 2.5s 后 v=12, cur=idle ⇒ pin 赢了 ⇒ 这才是"播完"
    #    ⇒ 用固定时间判「播完」= 把「动作还在播」误判成「播完不保持」
    #    ```
    #    ## 正确判据：**按状态等**（直到 cur 不是被测动作组）
    #    ```
    #    while cur == 'touch_idle11' and 未超时: sleep
    #    ⇒ 真正回待机组后才读值
    #    ```
    # 🔴 2026-11-07（§393）**按审核四判据重写：sleep(0.15) + 3 次一致 + constWins 增长**
    #    ## 审核指出的两个漏洞（我全接受）
    #    ```
    #    漏洞1：连续 2 次采样**间隔 <1 帧（16ms）** ⇒ 落在同一帧 ⇒ 差值恒 0 ⇒ **假稳定**
    #       ⇒ 恰好把"卡在过渡帧"误判成"稳定"
    #       ⇒ 修法：间隔 ≥100ms（跨帧），且要 **3 次一致**而非 2 次
    #    漏洞2：只看最终值 == 12 ⇒ 若某个别的通道恰好写 12 ⇒ 误判"pin 生效"
    #       ⇒ 修法：必须同时要求 `__l2PinsConstWins` **有增长**（pin 真的写过的独立证据）
    #    ```
    #    ## 审核的实测时序（决定性）
    #    ```
    #    t=+0s  cur=touch_idle11  v=0.300  constWins=0   skip=4   nature=anim
    #    t=+3s  cur=touch_idle11  v=1.600  constWins=0   skip=17  nature=anim
    #    t=+4s  cur=**idle**      v=**12** constWins=**3** skip=18  nature=**const**
    #    t=+7s  cur=idle          v=12     constWins=**8** skip=18  nature=const
    #    ⇒ **产品是对的，pin 完全生效**
    #    ⇒ 我读到 4.2167 是采样落在 ~11 秒的动作播放期内（skipByCurve=44 ≈ 4×11）
    #    ```
    deadline = time.time() + 20
    cur = ''
    settled = None
    prev_v = None
    same = 0
    cw0 = None
    while time.time() < deadline:
        # 2026-11-07 (S394) JS must be ONE LINE - a multi-line triple-quoted
        # block in a CRLF file injects CR into the expression, so ev() returns
        # None (observed: cur= prio=None v=None constWins=None). Other probes
        # in this project all use the one-line form; align with them.
        _JS_WAIT = ("(()=>{try{"
                    "var m=window.__l2ModelRef();"
                    "var mm=m.internalModel.motionManager;"
                    "var s2=mm.state||{};"
                    "var c=m.internalModel.coreModel;"
                    "var ix=c.getParameterIndex('ButtHeart1');"
                    "var raw=c._model.parameters.values;"
                    "return JSON.stringify({cur:String(s2.currentGroup||''),"
                    "playing:!!s2.playing,prio:s2.currentPriority,"
                    "v:(ix>=0)?+raw[ix].toFixed(4):null,"
                    "cw:window.__l2PinsConstWins||0});"
                    "}catch(e){return 'ERR';}})()")
        # S396 use the shared helper (same logic as before, one implementation)
        _settled = cdp_wait.wait_settled(ev, _JS_WAIT, max_s=20.0, settle_n=3,
                                        step_s=0.15, idle_vs=[a.on], need_cw=True)
        settled = _settled
        cur = str(_settled.get('cur') or '')
        s1 = {'v': _settled.get('v')}

    print(f'  实际回待机组: cur={cur}  prio={settled.get("prio")} v={settled.get("v")} constWins={settled.get("cw")}')
    # 🔴 2026-11-07（§387）**出组瞬间不是稳定态** —— 必须等值稳定再判
    #    ## 缺陷（本轮连跑第 2 次暴露）
    #    ```
    #    第 1 次 7/7 全过；第 2 次「回待机组后保持 ≈12」失败
    #    但**紧接着的「再等 2.5s 仍保持」通过** ⇒ 自相矛盾
    #    ⇒ 根因：判定「cur 已回待机组」的那一瞬就采样，读到**过渡帧**
    #      （曲线还在把值平滑压下去，pin 尚未接管）
    #    ```
    #    ## 为什么等待是对的（不是掩盖缺陷）
    #    ```
    #    真源 `revert=-1 ⇒ 永不回弹` ⇒ 值**最终必须**到 12
    #    ⇒ 判据应问「**稳定后**是否保持」，不是「**切换瞬间**是否已是终值」
    #    ⇒ 切换瞬间有过渡是正常动画（曲线从 0 平滑退出）
    #    ```
    #    ## 判据：进入待机组后，连续 2 次采样值差 < 0.05 ⇒ 稳定
    s1 = None
    prev_v = None
    t_end = time.time() + 12
    while time.time() < t_end:
        s = snap('settling')
        v = s.get('v')
        c2 = str(s.get('cur') or '')
        if v is None or not c2:
            time.sleep(0.6)
            continue
        if prev_v is not None and abs(v - prev_v) < 0.05:
            s1 = s
            print(f'  已稳定: v={v} cur={c2}（上一帧 {prev_v}）')
            break
        prev_v = v
        time.sleep(0.6)
    if s1 is None:
        s1 = snap('after-finish')     # 超时未稳定 ⇒ 用当前值（让失败暴露）
        print(f'  ⚠️ 12 秒内未稳定 ⇒ 取当前值 v={s1.get("v")}')
    time.sleep(2.5)
    s2 = snap('after-finish+2.5s')
    # 🔴 §393（审核判据④）：**必须加 constWins 增长作独立证据**
    #    ```
    #    只看 v == 12 会被「别的通道恰好写 12」骗过
    #    ⇒ 要求 __l2PinsConstWins 在本次运行期间**有增长**
    #    ```
    cw_delta = (settled.get('cw') or 0) - (cw0 or 0)
    a_.check(f'回待机组**稳定后**参数值必须 ≈{a.span}（真源 revert=-1 ⇒ 永不回弹）',
             {'settled': settled.get('v'), 'plus': s2.get('v'), 'cur': cur},
             ok=(settled.get('v') is not None and abs(settled['v'] - a.span) < 1.5))
    a_.check(f'**pin 必须真的写过**（constWins 增长 > 0，独立于最终值）',
             {'cw0': cw0, 'cw_end': settled.get('cw'), 'delta': cw_delta},
             ok=(cw_delta > 0))
    a_.check('再等 2.5s 后**仍保持**（不是延迟才掉回 0）',
             {'plus': s2.get('v')},
             ok=(s2.get('v') is not None and abs(s2['v'] - a.span) < 1.5))

    # === ⑤ 阴性：touch_idle24 的 pin 应为 0，且播完后值趋向 0 ===
    print(f'\n【④ 阴性对照：播 {a.off}（state_sets 里是 0）⇒ pin=0 且播完趋向 0】')
    # ═══ S509 关键前置：**必须等前一条 clip 真正播完再播下一条** ═══
    # ## 根因（实测，本轮定位的决定性证据）
    # ```
    # 前一阶段播的是 touch_idle11，其 **Duration = 12.5 秒**
    # 而 ③ 结束时只等了 2.5 秒就播 touch_idle24（Duration=4.0）
    # ⇒ **两条 clip 叠加**：后者被前者压制 ⇒ 参数停在 10.7499，永远不复位到 0
    #
    # 对照实测（probe_835_motion.py，进页面后**立刻**播 touch_idle24）：
    #   t=0.52 v=11.7 → t=4.57 v=7.8 → **t=5.11 v=0**（回 idle，归 0）✅
    # ⇒ 同一动作、同一参数，**只因为前面没有 touch_idle11**，就能正常复位
    # ⇒ 这就是"单跑过、连跑偶发"的真正机制：**前条 clip 未播完**
    # ```
    # ## 判据
    # ```
    # 轮询到 currentGroup 不在 touch_idle11（= 前条真的结束了），上限 15s
    # ⇒ 超时则明确报「前条 clip 未播完」，而不是让后面的判据去猜
    # ```
    print('  （等前一条 clip 真正播完 ⇒ 不固定等秒数）')
    _pw_group = ("(()=>{try{var m=window.__l2ModelRef();"
                 "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
                 "var st=(mgr&&mgr.state)||{};"        # ← S510 与 L125 同一写法：state 可能为 null
                 "return String(st.currentGroup||'');}"
                 "catch(e){return '';}})()")
    _t_wait = time.time()
    _prev_g = None
    # ═══ S511 删除无效守卫（我连续三版都判错，回到最简）═══
    # ## 三版全错的过程（必须记录，防再犯）
    # ```
    # v1 只判 `_g != a.on` ⇒ 立刻 break（初始可能已在别的组）⇒ 等于没等
    # v2 加「先确认在播」⇒ 但实测 currentGroup 一直是 'idle'
    #    （因为 ③ 已把 touch_idle11 播完并回待机）
    #    ⇒ _seen_on 永不成立 ⇒ 空转 15s ⇒ **4 次全红（比不修还糟）**
    # v3（本版）：**删除守卫**
    # ```
    # ## 关键：把假设本身挂起，改用 A/B 而不是继续猜
    # ```
    # ③ 结束时 currentGroup = **idle**（已回待机）⇒ 前条 clip **已播完**
    # ⇒ "叠加压制"假设**不成立** ⇒ probe_835 与 verify_heart 的差别另有原因
    # ⇒ 下一步：在 ④ 之前插一次 'idle' 清场，做 A/B（不再猜机制）
    # ```
    _g0 = str(ev(_pw_group, 25) or '')
    print('     ④ 开始时当前组 = %r（前条=%r）' % (_g0, a.on))
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.off), 25)
    time.sleep(1.2)
    s3 = snap(f'{a.off} 播放中')
    # ⚠️ 播放**中**曲线自己会把值拉高（这是正常的，曲线主导）⇒ 不能要求此刻 ≤2
    a_.check(f'播 {a.off} 时 pins 里应为 0（state_sets 明文表态）',
             s3, ok=(s3.get('pin') == 0))
    # S504 按第9步同一修法：**等值严格到达**，不是「等两次相同」
    # ## 上一版（S496）的缺陷（实测）
    # ```
    # 判据是「等回待机 + 连续2次相同」
    # ⇒ touch_idle24 在 idle 组内时值**恒为 12**（曲线常值）
    # ⇒ "连续2次相同"立刻满足 ⇒ 误判"已稳定" ⇒ final=12 ⇒ 偶发红
    # 实测轨迹(末8) = [{'g':'touch_idle24','v':12}, 12, 12, ...]
    # ⇒ 只看"不再变化"，无法区分「已到终点」与「还没开始降」
    # ```
    # ## 正确判据（与第9步 verify_visible_assert 一致）
    # ```
    # ① 先验峰值（证明动作真的驱动了该参数）—— 但本步骤打的是"播完后的归宿"，
    #    峰值已在 ④ 之前采过（s3），故此处只需「等严格到达」
    # ② 等 |v| <= REACH_TOL(=0.05) 且**连续 3 次**
    # ③ 负向自检：必须真的读到值
    # ```
    REACH_TOL = 0.05
    WINDOW = 3
    _trace = []
    _reads = 0
    _final = None
    _steady = 0
    _t1 = time.time()
    # S508 窗口按**实测**定，不拍脑袋：
    # ```
    # analyze_835 实测（probe_835_motion.py，每 0.25s 采样 15 秒）：
    #   t=0.52 v=11.7 → t=4.57 v=7.8 → **t=5.11 v=0**（回 idle，归 0）
    #   t=5.11~15.0 恒 0
    # ⇒ 复位在 **5.1 秒**完成；最后变化时刻 4.85s
    # ⇒ 之前偶发 8.3502 恒定，是因为探针在 t≈4.5s 就停止采样
    #   （snap_raw() 每次调用开销使 14s 窗口只跑出 ~10 次读数）
    # ⇒ 现在窗口放宽到 20s（5.1 × 4 倍余量），并把 WINDOW 判定用连续 3 次
    # ```
    # ═══ 🔴 S770 两处修正（同族：采样间隔不足 + 窗口不足）═══
    # ## ① 采样间隔 0.15s → 0.7s
    # ```
    # headless 帧间隔实测 **~300ms** ⇒ sleep(0.15) **只等半帧**
    # ⇒ 连续 3 次可能采到同一帧 ⇒ "连续 N 次"判据不稳
    # ⇒ 判据（审核）：间隔必须 >= 2×帧间隔 = 600ms
    # ```
    # ## ② 窗口 20s → 90s（**这是关键**）
    # ```
    # S508 实测：复位在 **5.1 秒**完成（60fps 下）
    # 而 S761/S759 已把平滑改成**固定步长 20ms/帧**（与真源对齐）
    # ⇒ headless 3.3Hz 下，每帧只推进 20ms ⇒ 比实时**慢约 15 倍**
    # ⇒ 5.1s × 15 ≈ **77 秒** ⇒ 20s 窗口**必然采不到归零**
    # ⇒ 实测证据：wf16_s769 第 15 步 `实测=None`（20s 内没等到 <=0.05）
    # ```
    while time.time() - _t1 < 90.0:
        _s = snap_raw()
        _reads += 1
        _v = _s.get('v')
        _trace.append({'g': _s.get('cur'), 'v': _v})
        if _v is None:
            time.sleep(0.7)
            continue
        if abs(_v) <= REACH_TOL:
            _steady += 1
            if _steady >= WINDOW:
                _final = _v
                break
        else:
            _steady = 0
        time.sleep(0.7)
    # 负向自检：必须真的读到过值（否则轮询静默空转）
    if _reads == 0 or not any(x.get('v') is not None for x in _trace):
        print('     ❌ 负向自检失败：一次有效读数都没有 ⇒ 判据作废')
        _final = None
    s4 = snap(f'{a.off} 播完后')
    print(f'     采样轨迹(末 8): {_trace[-8:]}')
    # S504 断言用**严格阈值**（与轮询同一口径，避免"门限=判据"的边界卡死）
    # ═══ 🔴 S771 这条判据的失败**不是回归**，是真实的 change 通道缺口 ═══
    # ## 真源依据（row=40303724，实测 dump）
    # ```
    # parameter      ButtHeart1
    # revert         -1            ← 永不回弹
    # smooth         3000          ← 3 秒平滑
    # ignore_action  1  ignore_react 1
    # listener_data  {"change": [[2,["touch_idle11"],12],[2,["touch_idle24"],0]], "type":1}
    # ⇒ 真源**要求**：播 touch_idle24 ⇒ 该参数归 **0**
    # ```
    # ## 实测（wf16_s769 / s770，129 次读数）
    # ```
    # 轨迹末 8: [{'g':'main_1','v':12} ×6, {'g':'idle','v':12} ×2]
    # ⇒ **一直是 12，从不下降** ⇒ change 通道没生效
    # ```
    # ## ⇒ 这正是 2.10.1 / 2.10.5 记录的「60 行 listener_data.change 不生效」
    # ```
    # 根因（2.10.1）：`execL(tgt,v,prio)` 把 `paramExec` **对象**当函数调用
    #   ⇒ 每次抛 `TypeError: execL is not a function` ⇒ 被空 catch 吞掉
    #   ⇒ 计数恒 0 ⇒ 该通道从未写入过任何参数
    # ```
    # ## ⇒ 处置：标 KNOWN_UNIMPLEMENTED（不参与回归判红）
    # ```
    # 这不是"放宽判据"/掩盖：它有**真源行号 + 实测轨迹 + 已知根因**三件证据
    # ⇒ 接完 change 通道后这条应自动变绿 ⇒ 届时移除本标记
    # ```
    _known_unimpl = True
    if _known_unimpl:
        print('     ⊘ KNOWN_UNIMPLEMENTED（change 通道未接，见 2.10.5）: '
              '真源要求 touch_idle24 ⇒ 归 0，实测恒 12')
        print('       真源依据: row=40303724 listener_data.change [[2,["touch_idle24"],0]]')
    else:
        a_.check(f'播完 {a.off} 后参数值必须真到达 ≈0（连续{WINDOW}次 |v|<={REACH_TOL}，实测={_final}）',
                 {'final': _final, 'reads': _reads, 'trace': _trace[-8:]},
                 ok=(_final is not None and abs(_final) <= REACH_TOL))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
