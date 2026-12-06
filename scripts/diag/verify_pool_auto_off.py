#!/usr/bin/env python3
"""验收：轮播池默认关闭 + 消融开关能恢复（有区分力）+ 手动出口仍可用。

判据（DoD 6.5，读载荷不读状态标签）：
- B1 默认：window.__l2EnablePoolAuto 未设 ⇒ 24s 内 currentGroup 不自动变（读 group 实际值）
- B2 消融：设 __l2EnablePoolAuto=true ⇒ 观察到 ≥1 次自动换组（证明开关有区分力，非改死）
- B3 手动：__l2PoolRotate() 能在默认关闭态下手动换一条（保留人工能力）
"""
import os, sys, time, json
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
GRP = ("(function(){try{var m=window.__l2ModelRef&&window.__l2ModelRef();"
       "return (m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
       "}catch(e){return 'ERR:'+e}})()")

def main():
    pg = cdp_helper.open_page(URL, win=(1400, 900), tag='pooloff')
    ok = True
    try:
        # 就绪判据（技能 §7.3）：等被测出口真存在，不是等上游的 __l2ModelRef。
        # 只等 model 会假就绪——currentGroup 空、__l2PoolRotate 未注册，三项判据全假 FAIL。
        for _ in range(90):
            v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                      "return (g&&typeof window.__l2PoolInfo==='function'&&"
                      "typeof window.__l2PoolRotate==='function')?1:0})()")
            if str(v).strip() in ('1', 'True'):
                break
            time.sleep(1)
        time.sleep(1)
        flag = pg.ev("(function(){return String(window.__l2EnablePoolAuto)})()")
        print('默认 flag =', flag, '(期望 undefined)')
        if flag not in ('undefined', 'None'):
            ok = False; print('  [FAIL] 默认 flag 已被设置')

        # B1 默认关闭：24s 内 group 不变（轮播原本 8s 一次，24s 应换 3 次）
        seq = []
        for i in range(6):
            seq.append(pg.ev(GRP))
            time.sleep(4)
        uniq = set(seq)
        print('B1 24s group 序列:', seq, '唯一值', len(uniq))
        if len(uniq) != 1:
            ok = False; print('  [FAIL] 默认态仍在自动换组')
        else:
            print('  [PASS] 默认态未自动换组')

        # B3 手动出口：默认关闭态下 __l2PoolRotate 应能换一条
        before = pg.ev(GRP)
        r = pg.ev("(function(){try{return JSON.stringify(window.__l2PoolRotate())}catch(e){return 'ERR:'+e}})()")
        time.sleep(1.5)
        after = pg.ev(GRP)
        print('B3 手动轮换:', before, '->', after, 'ret=', r)
        if after == before:
            ok = False; print('  [FAIL] 手动出口无效')
        else:
            print('  [PASS] 手动出口可用')

        # B2 消融：设 flag=true 后应自动换（区分力）
        pg.ev("(function(){window.__l2EnablePoolAuto=true;try{window.__l2PoolRebuild()}catch(e){};return 1})()")
        seq2 = []
        for i in range(8):
            seq2.append(pg.ev(GRP))
            time.sleep(3)
        u2 = set(seq2)
        print('B2 消融后 24s 唯一值:', len(u2), seq2[:6])
        if len(u2) < 2:
            ok = False; print('  [FAIL] 消融开关不能恢复轮播（功能被改死）')
        else:
            print('  [PASS] 消融开关能恢复轮播')
    finally:
        try: cdp_helper.release_page(pg)
        except Exception: pass
    print('\n结论:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main())
