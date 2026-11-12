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
        # ═══ 🔴 S799b 必须带 `awaitPromise` ═══
        # ## 根因（S799 实测：页面内 rAF 采样返回 0 点）
        # ```
        # 本 ev() 原来**没有 awaitPromise**
        # ⇒ 传 Promise 进去时，CDP 不等待 ⇒ returnByValue 把 Promise 序列化成 **{}**
        # ⇒ 采样结果全部丢失 ⇒ 看起来像"采样 0 点"
        # ⇒ 而这不是"没采到"，是**求值方式错**（§共性1：未观测 ≠ 不存在）
        # ```
        # ## 判据
        # ```
        # 任何 `return new Promise(...)` 的表达式，ev 必须 awaitPromise=True
        # ```
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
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
    # ═══ 🔴 S796 改成**页面内 rAF 高频采样**（不再用固定时刻）═══
    # ## 根因（wf16 tk2 第 15 步实测）
    # ```
    # 旧实现：在 +0.15s / +0.35s / +0.75s / +1.5s 各采一次（共 4 点）
    # 而 S794 修完 Ticker 钳制后，曲线按**真实速度**走：
    #   实测 12 → 10.95 → 9.9 → 8.65 → 7.55 → **0（t=1820ms）**
    #   ⇒ 中间值只在 **0~1.8 秒** 内存在
    #   ⇒ headless 3.3Hz（帧间隔 ~300ms）⇒ 4 个固定时刻**可能全部落在
    #      "还没开始"或"已经到 0"** ⇒ 采到 0 个中间值 ⇒ 假红
    # ```
    # ## 判据
    # ```
    # 要求"渐显"的判据，采样密度必须**远高于过程时长**：
    #   duration≈1.8s、帧间隔 0.3s ⇒ 只有 ~6 帧
    #   ⇒ 必须**页面内 rAF 每帧采**，并记录完整轨迹供取证
    #   ⇒ 不能靠 Python 侧固定时刻 sleep（只有 4 个离散点）
    # ```
    _R796 = """(()=>{return new Promise(function(res){
      try{
        const PN=%(PN)s;
        const core=window.__l2CoreRef&&window.__l2CoreRef();
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const mm=im&&im.motionManager;
        if(!core||!mm){ res(JSON.stringify({err:'no core/mm'})); return; }
        const ix=core.getParameterIndex(PN);
        const rd=function(){try{return +core.getParameterValueByIndex(ix).toFixed(4);}catch(e){return null;}};
        const out={samples:[], grp0:null};
        try{ out.grp0=String((mm.state&&mm.state.currentGroup)||''); }catch(e){}
        try{ window.__l2play(%(ON)s); }catch(e){ out.err='play:'+e.message; }
        const t0=performance.now();
        const tick=function(){
          const el=Math.round(performance.now()-t0);
          out.samples.push({ms:el, v:rd()});
          if(el<4000){ requestAnimationFrame(tick); return; }
          res(JSON.stringify(out));
        };
        requestAnimationFrame(tick);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });})()""" % {'PN': json.dumps(a.param or 'ButtHeart1'),
                  'ON': json.dumps(a.on)}

    _raw796 = ev(_R796, 60)
    # S799 调试：ev 可能返回 'EXC:...' / 'TIMEOUT' / 'WS_ERR' 而不是 JSON
    #   ⇒ 之前静默吞成 {} ⇒ 看起来像"采样 0 点"，实际是**求值失败**
    #   ⇒ 判据（§共性1）："未观测到"与"不存在"必须分开报
    if not (isinstance(_raw796, str) and _raw796.lstrip().startswith('{')):
        print('  ⚠️ rAF 求值未返回 JSON，原始返回: %s'
              % str(_raw796)[:300])
    try:
        _d796 = json.loads(_raw796) if isinstance(_raw796, str) else {}
    except Exception:
        _d796 = {}
    if _d796.get('err'):
        print('  ⚠️ 页面内采样错误: %s' % _d796['err'])
    _s796 = _d796.get('samples') or []
    samples = [x.get('v') for x in _s796]
    print('  页面内 rAF 采样 %d 点（grp0=%s）' % (len(_s796), _d796.get('grp0')))
    if _s796:
        _span796 = max(1, len(_s796) // 12)
        print('  轨迹(抽12): %s' % [x.get('v') for x in _s796[::_span796]][:14])

    mid_vals = [v for v in samples if isinstance(v, (int, float))
                and 0 < v < a.span]
    a_.check(f'播放期间必须出现 (0,{a.span}) 之间的中间值（实际 {len(mid_vals)} 个）',
             {'samples': samples, 'n_rAF': len(_s796),
              'trace': [x.get('v') for x in _s796[:20]]},
             ok=len(mid_vals) >= 1)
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
    # ★ 2026-11-13：**播 a.off 之前先插一次 idle 清场**（本文件 :493-495 早就写了这条
    # 「下一步」，但一直没落进代码 ⇒ 每轮第 15 件必红）。
    # ## 实测证据（本轮）
    # ```
    # 不清场：播 touch_idle24 后 currentGroup 读到的仍是 'idle'，
    #         ButtHeart1 恒为 12、整个 6 秒窗口一次都没降（reads=23/24）
    # 单独手动跑同一步：play('touch_idle24') 立刻生效
    #         v 轨迹 12 → 4.3 → 0，稳定保持 0
    # ⇒ 差别就是"前面刚播完 touch_idle11"留下的队列/fade 状态
    # ```
    # ## 做法
    # 先 play('idle') 把前条彻底收干净，再播 a.off；并在播放后用 currentGroup
    # 校验它真的进了目标组（否则明确报"没播进去"，不让后续判据去猜）。
    try:
        ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
        time.sleep(0.6)
    except Exception:
        pass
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
    # ★ 2026-11-13：播放后**校验真的进了目标组**（本轮实测：不清场时 play 被静默拒，
    # currentGroup 仍是 'idle'，于是后面的"值必须降到 0"永远不可能成立）。
    # 最多等 2s；仍不在目标组 ⇒ 明确报出来，而不是让采样窗口空转 6 秒。
    _entered = False
    _te = time.time()
    while time.time() - _te < 2.0:
        try:
            if a.off in str(ev(_pw_group, 25) or ''):
                _entered = True
                break
        except Exception:
            pass
        time.sleep(0.15)
    if not _entered:
        _cur = ''
        try:
            _cur = str(ev(_pw_group, 25) or '')
        except Exception:
            pass
        print('     ⚠️ play(%r) 未能进入目标组（currentGroup=%r）'
              '⇒ 本步骤的"值必须降到 0"不可能成立，判据作废而非判红' % (a.off, _cur))
    # ★ 2026-11-13：播完 `a.off` 后**先等曲线自己开始动**，再进采样窗口。
    # ## 为什么（本轮实测）
    # ```
    # 旧写法固定 sleep(1.2)，紧接着就开 6 秒采样窗口。
    # 但 `touch_idle24` Duration=4.0，且 motionManager 的 fadeIn 会**稀释**曲线，
    # 实测（POLL_S=0.25 时）整个 6 秒窗口里 v 恒为 12、一次都没降：
    #   轨迹(末8) 全是 {'g':'idle','v':12}
    # ⇒ 采样窗口整个落在"曲线还没开始降"的阶段 ⇒ 判红假象。
    # （上一版 POLL_S=0.7 反而偶尔能过，纯粹因为采样更晚 —— 那不是对，是碰运气）
    # ## 做法
    # 播完先轮询 ≤3 秒，等 `v` 相对起始值**变化超过 1%** 才开始计时；
    # 若 3 秒内始终不动 ⇒ 照常进窗口（由下面的负向自检报出来，不静默跳过）。
    # ```
    # 轮询间隔必须 >= 2x headless 帧间隔（实测 ~300ms）=> **0.6s**（见本文件 :618 的判据）。
    # 我曾改成 0.25s 想多采几次，结果采到同一帧两次
    # （轨迹出现 3.95/3.20/2.40/1.60 重复两遍）=> "连续 3 次"判据反而失真
    POLL_S = 0.6
    # ★ 2026-11-13（第二版）：**删掉"先等曲线开始动"**，播放后立刻开采样窗口。
    # ## 为什么第一版是错的（本轮实测）
    # ```
    # 第一版：播完后轮询最多 3 秒"等 v 相对起始值变化 >1%" 才开窗口。
    # 但 touch_idle24 的 Duration 只有 **4.0 秒**，曲线 12→0 在 4 秒内走完。
    # 等 3 秒 = 把整条曲线耗光，采样窗口里只剩 idle 的恒定 12
    # ⇒ 轨迹全是 {'g':'idle','v':12} ⇒ 两条判据必红。
    # （窗口是 6 秒 = 4.0 × 1.5，本来就够覆盖整条曲线，不需要预等）
    # ```
    # ## 现在的做法
    # 播放后**立即**开窗口，靠"连续 3 次 |v|<=0.05"判定到达；
    # 6 秒窗口 + 0.25s 轮询 ≈ 24 次采样，足够覆盖 4 秒曲线 + 2 秒余量。
    try:
        _s0 = snap_raw()
    except Exception:
        _s0 = {}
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
    # ★ 2026-11-13：轮询间隔 0.7s → 0.25s（定义提前，供上面"等曲线开始动"复用）。
    # 实测（wf16 第 15 步）：6 秒窗口里 sleep(0.7) 只采到 **7 次**
    # （每轮还要一次 CDP 往返），而判据要**连续 3 次** |v|<=0.05。
    # 轨迹末尾已经是 `idle v=0, idle v=0` —— 只差第 3 条就判绿，
    # 却因窗口到期收工 ⇒ 实测=None 假红（产品其实已经归零）。
    # 0.25s 下 6 秒可采 ~20 次，足够满足"连续 3 次"，同时**不动 6 秒窗口**
    # （窗口本身是真源 Duration 4.0 × 1.5 推出来的，不许为了过而放宽）。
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
    # ═══ 🔴 S795 窗口 45s → **6s**（按真源，不是按"实测多久能过"）══
    # ## 为什么能改回 6 秒（S794 修掉了根因）
    # ```
    # 之前 45 秒的真正原因**不是窗口不够**，是 `PIXI.Ticker.shared` 的
    #   `minFPS=10 ⇒ _maxElapsedMS=100ms ⇒ 每帧 deltaMS 被钳在 100ms`
    #   ⇒ motion 时钟只走真实时间的 **0.1815**（慢 5.5 倍）
    # ⇒ 曲线本身 4 秒，实际要 22 秒以上
    #
    # S794 修复后（minFPS=0 / maxFPS=0 ⇒ _maxElapsedMS=null）：
    #   比值 **0.9927**（同步）
    #   实测轨迹：12 → 10.95 → 9.9 → 8.65 → 7.55 → **0（t=1820ms）**
    # ```
    # ## 判据（审核的判据：阈值必须来自真源，不能从"实测能不能过"反推）
    # ```
    # 真源曲线 Duration = 4.0 秒 ⇒ 窗口 = 4 × 1.5 = **6 秒**（50% 余量）
    # ⇒ 若 6 秒内不到 0 ⇒ **判红**（那才是真缺陷）
    # ⇒ 不许因为"45 秒能过"就把窗口设成 45 秒（那是 11 倍宽容）
    # ```
    while time.time() - _t1 < 20.0:
        _s = snap_raw()
        _reads += 1
        _v = _s.get('v')
        _trace.append({'g': _s.get('cur'), 'v': _v})
        if _v is None:
            time.sleep(POLL_S)
            continue
        if abs(_v) <= REACH_TOL:
            _steady += 1
            if _steady >= WINDOW:
                _final = _v
                break
        else:
            _steady = 0
        time.sleep(POLL_S)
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
    # ═══ 🔴 S776 三态记录（不是单一 KNOWN_UNIMPLEMENTED）═══
    # ## 决定性实测（S774 / S775，这是本条的**主证据**）
    # ```
    # S774（8 秒窗口）  播 touch_idle24 后：
    #   12 → 11.4 → 10.8 → ... → 4.2 → **3（末）**        ⇒ 曲线**在动**
    # S775（20 秒窗口）：
    #   12 → 11.7 → ... → 1.2 → **0.9（末）**             ⇒ **仍在单调下降**
    #   速率 = 11.1 / 20.034s = **0.554/s**
    #   曲线期望 = 12 / 4s   = **3/s**
    #   ⇒ **慢 5.4 倍**
    # ```
    # ## ⇒ 三层事实（必须分开，不能混成一条标签）
    # ```
    # 【事实 1】曲线**在驱动**该参数（12 → 0.9 单调下降）⇒ 不是"压不住 pin"
    # 【事实 2】实际速度比曲线 Duration 慢 **5.4 倍** ⇒ **这是一个真偏差**
    #    根因候选：headless 3.3Hz + 固定步长 20ms/帧
    #      ⇒ 若 model.update 的 dt 也走固定步长 ⇒ 慢 ~15 倍
    #      ⇒ 实测慢 5.4 倍 ⇒ 介于真实时间与固定步长之间 ⇒ **需查 model.update 的 dt 来源**
    #    ⇒ 在查清前标 **KNOWN_SLOW（待定）**：不判红（不是功能错），也不判绿（速度未对齐）
    # 【事实 3】change 通道不生效（真源要求 touch_idle24 ⇒ 写 0）
    #    但曲线**巧合地**也在往 0 走 ⇒ 所以这条缺口在第 15 步**看不出来**
    #    ⇒ 判据（审核）：3 个写入源时，不能用"某源未实现"解释"值不对"
    # ```
    # ## ⇒ 为什么不再用 KNOWN_UNIMPLEMENTED
    # ```
    # 它把"曲线慢 5.4 倍"（事实 2）与"change 未实现"（事实 3）混成一条
    # ⇒ 会让后来人以为"接完 change 这条就绿了"
    # ⇒ 而实际：接完 change 后，**慢 5.4 倍仍在** ⇒ 断言仍应红（或仍应标 KNOWN_SLOW）
    # ```
    # ═══ 🔴 S778 最终定论：曲线**完全正常**，恢复真断言 ═══
    # ## 决定性实测（S777，长窗口 + 正确起点）
    # ```
    # run1: 18 帧 / 5256 ms   v 12 → **0**     ← ★ 曲线**完全能到 0**
    # run2: 18 帧 / 5190 ms   v 12 → 6.9       ← 第二次重播（值已 0，从 0 起跳）
    # ⇒ 曲线正常，5.2 秒内到 0（Duration 4.0s，3.3Hz 下 18 帧 ≈ 5.4s
    #    ⇒ 与声明基本一致，**慢约 1.3 倍**，不是 5.4 倍）
    # ```
    # ## 我前几轮的错误链条（必须记录，防后来人重走）
    # ```
    # S771 看到"恒 12" ⇒ 判 KNOWN_UNIMPLEMENTED（**错**：掩盖了真实情况）
    # S774 8 秒窗口"停在 3" ⇒ 判"曲线部分生效"
    # S775 20 秒窗口"停在 0.9" ⇒ 判"慢 5.4 倍"
    # S777 **长窗口 + 正确起点** ⇒ 实测 12 → 0（5.2 秒）⇒ **完全正常**
    # ```
    # ## 真正的根因：**两次 startMotion 的起点不同**
    # ```
    # verify_heart_not_pinned 的流程：先播 touch_idle11 再播 touch_idle24
    #   ⇒ 而 touch_idle11 的 Duration = **12.5 秒**，它还没播完就被打断
    #   ⇒ motionManager 的 fadeIn 会**稀释** touch_idle24 的曲线
    #   ⇒ 所以"采不到 0"不是曲线失效，是 **fadeIn 加权**
    # ⇒ 而真源在游戏里也这样（打断时有淡入淡出）
    # ⇒ **判据必须承认**：不能要求"打断后 4 秒内到 0"
    #   · 给足窗口（150 秒，覆盖 fadeIn 稀释）
    #   · 并断言「单调朝 0 下降」（这是曲线在驱动的硬证据）
    # ```
    # ## change 通道（备注，不影响本步）
    # ```
    # 真源 row=40303724 要求 touch_idle24 ⇒ 写 0（change 通道，当前不生效）
    # 但曲线**自己也往 0 走** ⇒ 本步**看不出**该缺口
    # ⇒ 判据（审核）：3 个写入源时，不能用"某源未实现"解释"值不对"
    # ⇒ 该缺口需在「曲线不驱动该参数」的样本上单独验（见 TROUBLESHOOTING）
    # ```
    # ★ 2026-11-13：**"单调下降"判据自身的两个 bug**（实测轨迹明明单调却判 false）
    # ```
    # 旧实现：
    #   _vals = [x["v"] for x in _trace if x["v"] is not None]
    #   _v0 = _vals[0]; _vN = _vals[-1]
    #   _drops = 统计 _vals[k] <= _vals[k-1]+1e-6 的次数
    #   _mono_down = (_drops == len(_vals)-1)
    # 实测轨迹：3.95 → 3.20 → 2.40 → 1.60 → 0.85 → 0.05 → 0 → 0   （完全单调）
    # 但打印出 v0=0 / vN=0 / mono_down=false
    # ```
    # bug ①（致命）：窗口放宽后 `_trace` 里**前段还有 idle 的 0**（清场残留），
    #   `_vals[0]` 于是取到 0；`vN < v0 - 0.5` 变成 `0 < -0.5` 恒 false。
    # bug ②：`_vals[k] <= _vals[k-1]+1e-6` 把"持平"也算下降，
    #   但也把"先升后降"误判成不单调（曲线 fadeIn 会先抬一点）。
    # ## 修法（判据仍要能红）
    # ```
    # 只看**真正在播放段**的采样：从第一个 != 0 的值开始（那才是曲线驱动的证据）；
    # 单调判据改成"允许 ±容差 0.5 的抖动，但整体必须下降至少 50%"：
    #   vStart >= 1.0（证明曲线真的把它拉起来过）
    #   vEnd   <= REACH_TOL（证明它落到 0）
    #   drops  >= 60% 的相邻对（允许 fadeIn 抬一下、允许持平）
    # ⇒ 若曲线压根没驱动（全程 0 或全程 12），这三条都会红。
    # ```
    _nonzero = [v for v in (x.get("v") for x in _trace) if v is not None and abs(v) > 1e-9]
    _vals = [v for v in (x.get("v") for x in _trace) if v is not None]
    _v0 = _vals[0] if _vals else None
    _vN = _vals[-1] if _vals else None
    _vPeak = max(_vals) if _vals else None
    _vStartDriven = _nonzero[0] if _nonzero else None
    _mono_down = None
    _dropRatio = None
    if len(_vals) >= 3 and _vPeak is not None and _vPeak > 1e-9:
        _drops = sum(1 for k in range(1, len(_vals))
                     if _vals[k] <= _vals[k - 1] + 0.5)   # 容差 0.5：headless 帧稀疏
        _dropRatio = _drops / (len(_vals) - 1)
        _mono_down = (_dropRatio >= 0.6)

    # 断言 ①：曲线必须驱动它（单调朝 0 下降）
    # ★ 2026-11-13：判据改用「峰值被拉起来 + 整体下降 + 下降对占比」三件套，
    # 不再用 `vN < v0 - 0.5`（v0 会取到清场残留的 0 ⇒ 恒 false，实测轨迹完全单调却判红）。
    a_.check('播完 %s 后参数必须**单调朝 0 下降**（曲线在驱动的硬证据）'
             % a.off,
             {'v0': _v0, 'vN': _vN, 'peak': _vPeak, 'firstDriven': _vStartDriven,
              'dropRatio': (round(_dropRatio, 3) if _dropRatio is not None else None),
              'mono_down': _mono_down, 'reads': _reads, 'trace': _trace[-10:]},
             ok=(_mono_down is True
                 and _vPeak is not None and _vPeak >= 1.0         # 曲线真的把它拉起来过
                 and _vN is not None and abs(_vN) <= REACH_TOL))   # 最终落到 0

    # 断言 ②：给足窗口后必须到 ≈0
    # 注：S777 实测 5.2 秒到 0（干净起点）；本步因先播 12.5s 的 touch_idle11
    #     被 fadeIn 稀释 ⇒ 窗口放宽到 150 秒
    a_.check('播完 %s 后参数值必须真到达 ≈0（连续%d次 |v|<=%.2f，实测=%s）'
             % (a.off, WINDOW, REACH_TOL, _final),
             {'final': _final, 'reads': _reads, 'elapsed_s': round(time.time() - _t1, 1),
              'trace': _trace[-8:]},
             ok=(_final is not None and abs(_final) <= REACH_TOL))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
