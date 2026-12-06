#!/usr/bin/env python3
"""验收：门控迁入 l2d_trigger.js 后接线仍通。

判据（读载荷）：
- G1 `__l2Gate` 出口存在且可调
- G2 未知目标 ⇒ blocked=false / why='allowed'（阴性对照）
- G3 播一个非待机动作后 `__l2GateDbg()` 有快照（证明 gateSets 真被调用，
      不是"定义了但没接线"）
- G4 快照结构完整（lastG/rowsN/hits/enN/igN/skKey/enable/ignore 都在）
"""
import json, os, sys, time
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 900), tag='gate')
    ok = True
    try:
        ready = False
        for _ in range(90):
            v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                      "return (g&&typeof window.__l2Gate==='function'"
                      "&&typeof window.__l2GateDbg==='function')?1:0})()")
            if str(v).strip() in ('1', 'True'):
                ready = True; break
            time.sleep(1)
        print('就绪:', ready)
        if not ready:
            return 1

        r1 = pg.ev("JSON.stringify(window.__l2Gate('__no_such_zone__'))")
        print('G2 未知目标:', r1)
        d1 = json.loads(r1)
        if d1.get('blocked') is False and d1.get('why') == 'allowed':
            print('  [PASS] 未知目标放行（阴性对照）')
        else:
            ok = False; print('  [FAIL] 未知目标应放行')

        # G3 播非待机动作 → gateSets 被调用 → 快照出现
        pg.ev("(function(){try{window.__l2play('touch_drag1');return 1}catch(e){return 0}})()")
        time.sleep(2.5)
        r3 = pg.ev("JSON.stringify(window.__l2GateDbg())")
        print('G3 播放后 GateDbg:', (r3 or '')[:220])
        d3 = json.loads(r3) if r3 and r3.startswith('{') else None
        if d3 and d3.get('lastG'):
            print(f'  [PASS] gateSets 真被调用（lastG={d3.get("lastG")}, rowsN={d3.get("rowsN")}）')
            need = ['lastG', 'rowsN', 'hits', 'enN', 'igN', 'skKey', 'enable', 'ignore']
            miss = [k for k in need if k not in d3]
            if miss:
                ok = False; print(f'  [FAIL] 快照缺字段 {miss}')
            else:
                print('  [PASS] 快照结构完整（8 字段齐）')
        else:
            ok = False; print('  [FAIL] 播放后无快照 ⇒ gateSets 未接线')

        # G4 真实区名结构完整
        r4 = pg.ev("JSON.stringify(window.__l2Gate('TouchBody'))")
        d4 = json.loads(r4) if r4 and r4.startswith('{') else {}
        print('G4 真实区名:', r4)
        if all(k in d4 for k in ('enable', 'ignore', 'blocked', 'why')):
            print('  [PASS] 真实区名返回结构完整')
        else:
            ok = False; print('  [FAIL] 结构不完整')
    finally:
        try: cdp_helper.release_page(pg)
        except Exception: pass
    print('\n结论:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
