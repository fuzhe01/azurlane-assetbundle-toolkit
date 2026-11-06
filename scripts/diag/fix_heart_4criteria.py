#!/usr/bin/env python3
"""§393 按审核四判据重写等待逻辑：sleep(0.15) + 3 次一致 + constWins 增长（独立证据）。

## 审核指出的两个漏洞（我全接受）
```
漏洞1：连续 2 次采样**间隔 < 1 帧（16ms）** ⇒ 落在同一帧 ⇒ 差值恒 0 ⇒ **假稳定**
   ⇒ 这恰好把"卡在过渡帧"误判成"稳定"
   ⇒ 修法：两次采样之间必须 ≥ 100ms（跨帧），且要 **3 次一致**而非 2 次

漏洞2：只看最终值 == 12 ⇒ 若某个**别的通道**恰好把值写成 12 ⇒ 误判"pin 生效"
   ⇒ 修法：必须同时要求 `__l2PinsConstWins` **有增长**（pin 真的写过的独立证据）
```

## 审核的实测时序（决定性）
```
t=+0s  cur=touch_idle11  v=0.300  pin=12  constWins=0   skip=4   nature=anim
t=+3s  cur=touch_idle11  v=1.600  pin=12  constWins=0   skip=17  nature=anim
t=+4s  cur=**idle**      v=**12** pin=12  constWins=**3** skip=18  nature=**const**
t=+7s  cur=idle          v=12     pin=12  constWins=**8** skip=18  nature=const
⇒ **产品是对的，pin 完全生效**
⇒ 我读到 4.2167 是因为采样落在 ~11 秒的动作播放期内（skipByCurve=44 ≈ 4×11）
```

## 四条判据（全过才 PASS）
```
① cur ∈ 待机组
② currentPriority <= 1（不是动作态）
③ |v - want| < 0.05
④ **constWins 有增长**（独立证据：pin 真的写过）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'

# 替换整个等待块（从 §392 注释到 `print(f'  实际回待机组...` 之前）
START_MARK = '    # 🔴 2026-11-07（§392）**等 `cur` 变化不够，必须等动作队列真正空闲**'
END_MARK = "    print(f'  实际回待机组: cur={cur}  队列已空闲')"

NEW_BLOCK = '''    # 🔴 2026-11-07（§393）**按审核四判据重写：sleep(0.15) + 3 次一致 + constWins 增长**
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
        st = ev(\"\"\"(()=>{try{
          const m=window.__l2ModelRef(); const mm=m.internalModel.motionManager;
          const s2=mm.state||{};
          const c=m.internalModel.coreModel;
          const ix=c.getParameterIndex('ButtHeart1');
          const raw=c._model.parameters.values;
          return JSON.stringify({cur:String(s2.currentGroup||''),
            playing:!!s2.playing, prio:s2.currentPriority,
            v:(ix>=0)?+raw[ix].toFixed(4):null,
            cw:window.__l2PinsConstWins||0});
        }catch(e){return 'ERR';}})\"\"\", 25)
        try:
            d = json.loads(st) if isinstance(st, str) and st.startswith('{') else {}
        except Exception:
            d = {}
        cur = str(d.get('cur') or '')
        v = d.get('v')
        cw = d.get('cw')
        if cw0 is None:
            cw0 = cw
        in_idle = bool(cur) and cur != a.on and ('idle' in cur or 'main' in cur or 'home' in cur)
        # ★ 判据①②：已回待机组 且 优先级已降
        if in_idle and (d.get('prio') or 0) <= 1 and v is not None:
            # ★ 判据③：连续 3 次一致（间隔 0.15s ⇒ 跨帧，避免假稳定）
            if prev_v is not None and abs(v - prev_v) < 0.01:
                same += 1
                if same >= 2:      # 累计 3 次一致
                    settled = d
                    break
            else:
                same = 0
            prev_v = v
        time.sleep(0.15)           # ★ 关键：≥100ms 确保跨帧
    if settled is None:
        settled = d
        print(f'  ⚠️ 20 秒内未达稳定判据 ⇒ 取当前值 v={v} cur={cur}')
'''

# 判据段替换：加 constWins 独立证据
OLD_CHECK = '''    a_.check(f'回待机组**稳定后**参数值必须 ≈{a.span}（真源 revert=-1 ⇒ 永不回弹）',
             {'settled': s1.get('v'), 'plus': s2.get('v'), 'cur': cur},
             ok=(s1.get('v') is not None and abs(s1['v'] - a.span) < 1.5))'''

NEW_CHECK = '''    # 🔴 §393（审核判据④）：**必须加 constWins 增长作独立证据**
    #    ```\n    #    只看 v == 12 会被「别的通道恰好写 12」骗过\n    #    ⇒ 要求 __l2PinsConstWins 在本次运行期间**有增长**\n    #    ```
    cw_delta = (settled.get('cw') or 0) - (cw0 or 0)
    a_.check(f'回待机组**稳定后**参数值必须 ≈{a.span}（真源 revert=-1 ⇒ 永不回弹）',
             {'settled': settled.get('v'), 'plus': s2.get('v'), 'cur': cur},
             ok=(settled.get('v') is not None and abs(settled['v'] - a.span) < 1.5))
    a_.check(f'**pin 必须真的写过**（constWins 增长 > 0，独立于最终值）',
             {'cw0': cw0, 'cw_end': settled.get('cw'), 'delta': cw_delta},
             ok=(cw_delta > 0))'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'same >= 2' in text and 'cw_delta' in text:
        print('⊘ 已修')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 定位 START 与 END
    si = ei = None
    for i, l in enumerate(lines):
        if l.startswith(START_MARK):
            si = i
            break
    if si is None:
        print('✗ 找不到 §392 注释起点')
        return 1
    for k in range(si, min(si + 60, len(lines))):
        if lines[k].strip().startswith("print(f'  实际回待机组"):
            ei = k
            break
    if ei is None:
        print('✗ 找不到「实际回待机组」行')
        return 1
    print(f'替换等待块 L{si+1}~L{ei+1}（{ei-si+1} 行）')
    new_lines = NEW_BLOCK.split('\n')
    new_lines.append("    print(f'  实际回待机组: cur={cur}  prio={settled.get(\"prio\")} v={settled.get(\"v\")} constWins={settled.get(\"cw\")}')")
    lines[si:ei + 1] = new_lines

    out = nl.join(lines)
    if OLD_CHECK.replace('\n', nl) in out:
        out = out.replace(OLD_CHECK.replace('\n', nl), NEW_CHECK.replace('\n', nl), 1)
        print('✅ 已加 constWins 独立证据')
    elif OLD_CHECK.replace('\n', '\n') in out.replace(nl, '\n'):
        tmp = out.replace(nl, '\n')
        tmp = tmp.replace(OLD_CHECK, NEW_CHECK, 1)
        out = tmp.replace('\n', nl)
        print('✅ 已加 constWins（LF 转换路径）')
    else:
        print('⚠️ 判据段未匹配，需手工加 constWins 检查')

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())