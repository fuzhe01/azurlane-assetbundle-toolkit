#!/usr/bin/env python3
"""验收：冷却模块迁入 l2d_trigger.js 后行为不变（阴阳对照）。

判据（DoD 6.5，读载荷）：
- C1 初始：debug() 里 until/lock 都为空
- C2 mark 后立即 blocked==true（冷却期内）
- C3 冷却走完（等 sec+0.3s）后 blocked==false，但 lock 仍在 ⇒ 仍 blocked
     （真源两道闸：①倒计时 ②互斥锁；这一步验证 ② 独立生效）
- C4 release 后 blocked==false（放行）── 阴性对照：证明 C3 的 true 来自 lock
- C5 clear 后 until/lock 都不含该键
- C6 debug().def === 4（真源缺省 limitTime）
"""
import json, os, sys, time
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
Z = 'zz_cooltest_zone'


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 900), tag='cool')
    ok = True
    try:
        ready = False
        for _ in range(90):
            v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                      "return (g&&typeof window.__l2CoolBlocked==='function'"
                      "&&typeof window.__l2CoolDbg==='function'"
                      "&&typeof window.__l2CoolClear==='function')?1:0})()")
            if str(v).strip() in ('1', 'True'):
                ready = True; break
            time.sleep(1)
        print('就绪:', ready)
        if not ready:
            return 1

        def dbg():
            return json.loads(pg.ev("JSON.stringify(window.__l2CoolDbg())"))

        d0 = dbg()
        print('C1 初始 debug:', d0)
        if d0.get('until') or d0.get('lock'):
            ok = False; print('  [FAIL] 初始应为空')
        else:
            print('  [PASS] 初始 until/lock 皆空')
        if d0.get('def') != 4:
            ok = False; print(f'  [FAIL] 缺省 limitTime 应为 4，实得 {d0.get("def")}')
        else:
            print('  [PASS] 缺省 limitTime = 4（真源 slot1 = 4）')

        # C2 mark(2s) → 立即 blocked
        pg.ev(f"(function(){{ window.__l2CoolMark('{Z}', 2); return 1; }})()")
        b1 = pg.ev(f"(function(){{ return window.__l2CoolBlocked('{Z}')?1:0; }})()")
        d1 = dbg()
        print('C2 mark 后 blocked:', b1, 'debug:', d1)
        if str(b1).strip() not in ('1', 'True'):
            ok = False; print('  [FAIL] 冷却期内应 blocked')
        else:
            print('  [PASS] 冷却期内 blocked（闸①）')

        # C3 等冷却走完 ⇒ 倒计时放行，但 lock 仍在
        time.sleep(2.4)
        b2 = pg.ev(f"(function(){{ return window.__l2CoolBlocked('{Z}')?1:0; }})()")
        d2 = dbg()
        print('C3 冷却走完 blocked:', b2, 'debug:', d2)
        lock_has = any(Z.lower() in str(x).lower() for x in (d2.get('lock') or []))
        until_has = any(Z.lower() in str(x).lower() for x in (d2.get('until') or []))
        if until_has:
            ok = False; print('  [FAIL] 倒计时应已清空')
        elif str(b2).strip() in ('1', 'True') and lock_has:
            print('  [PASS] 倒计时已清但 lock 仍在 ⇒ 仍 blocked（闸②独立生效）')
        elif not lock_has:
            ok = False; print('  [FAIL] lock 应仍在（mark 会置 lock）')
        else:
            ok = False; print('  [FAIL] 倒计时清 + lock 在，应 still blocked')

        # C4 release ⇒ 放行（阴性对照）
        pg.ev(f"(function(){{ window.__l2CoolRelease('{Z}'); return 1; }})()")
        b3 = pg.ev(f"(function(){{ return window.__l2CoolBlocked('{Z}')?1:0; }})()")
        print('C4 release 后 blocked:', b3)
        if str(b3).strip() in ('0', 'False', 'None'):
            print('  [PASS] release 后放行（证明 C3 的 true 来自 lock）')
        else:
            ok = False; print('  [FAIL] release 后应放行')

        # C5 clear
        pg.ev(f"(function(){{ window.__l2CoolMark('{Z}', 9); window.__l2CoolClear('{Z}'); return 1; }})()")
        d3 = dbg()
        has = any(Z.lower() in str(x).lower() for x in (d3.get('until') or []) + (d3.get('lock') or []))
        print('C5 clear 后 debug:', d3)
        if has:
            ok = False; print('  [FAIL] clear 后不应残留')
        else:
            print('  [PASS] clear 后 until/lock 都无该键')
    finally:
        try: cdp_helper.release_page(pg)
        except Exception: pass
    print('\n结论:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())