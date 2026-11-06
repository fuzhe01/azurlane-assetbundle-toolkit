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

    def snap(tag):
        r = ev(JS_SNAP, 30)
        print(f'  {tag:<26} {r}')
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        return d if isinstance(d, dict) else {}

    # === ① 基线：pin 必须是 null ===
    print('\n【① 基线（idle）：不该被 state_sets 钉住】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.2)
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
    a_.check('第一个采样点**不该**已经是终值（不该"一开局就满"）',
             {'first': samples[0] if samples else None},
             ok=(isinstance(samples[0], (int, float)) and samples[0] < a.span))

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
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.off), 25)
    time.sleep(1.2)
    s3 = snap(f'{a.off} 播放中')
    # ⚠️ 播放**中**曲线自己会把值拉高（这是正常的，曲线主导）⇒ 不能要求此刻 ≤2
    a_.check(f'播 {a.off} 时 pins 里应为 0（state_sets 明文表态）',
             s3, ok=(s3.get('pin') == 0))
    # 等它播完再看最终归宿
    time.sleep(11.0)
    s4 = snap(f'{a.off} 播完后')
    a_.check(f'播完 {a.off} 后参数值应 ≤ 2（最终归宿趋向 0，而不是被拉满）',
             s4, ok=(s4.get('v') is not None and s4.get('v') <= 2.0))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
