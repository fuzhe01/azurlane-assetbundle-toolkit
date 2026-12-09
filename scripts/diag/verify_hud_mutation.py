"""定向变异测试：验证新自测的断言真有区分力（DoD 6.5 双向）。

## 审核指出的问题
```
旧自测的两处零区分力：
  变异 2：op > 0.01 → op > 0        ⇒ 41 项全过（没测到）
  变异 4：whitelist 等字段写死     ⇒ 41 项全过（没测到）
```

## 本脚本对每个变异跑一次，要求 FAIL
用法：py -3 scripts/diag/verify_hud_mutation.py
"""
import io
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
TARGET = os.path.join(ROOT, 'gallery_src', 'l2d_hud_data.js')
TEST = os.path.join(ROOT, 'scripts', 'diag', 'probes', 'l2d_hud_data_selftest.js')
BAK = os.path.join(ROOT, '.diag', '_hud_mut_bak.js')

MUTATIONS = [
    ('M1 idle 写死 99',
     'out.idle = safe(() => {', 'out.idle = 99; (function(){ return (() => {'),
    ('M2 opacity 阈值 0.01 → 0',
     'if (vis && op > 0.01) {', 'if (vis && op > 0) {'),
    ('M3 whitelist 写死 0',
     'out.whitelist = enArr.length;', 'out.whitelist = 0;'),
    ('M4 wlIdle 写死空串',
     ".map((c) => c.slice('touch_idle'.length)).join('+');", ".map((c) => c.slice('touch_idle'.length));"),
    ('M5 view.zoom 写死 1',
     "zoom: numOf('__l2UserZoom', 'zoom', 1),", 'zoom: 1,'),
    # M6：整个"从模型取"的分支短路（含 __skinKey 与 settings.name）
    ('M6 跳过模型取 key',
     'if (m) {\n        if (m.__skinKey)', 'if (false) {\n        if (m.__skinKey)'),
    ('M7 able 写死 null',
     'if (typeof w.__l2CoolDbg !== \'function\') return null;',
     'return null; if (typeof w.__l2CoolDbg !== \'function\') return null;'),
    # M8：两处 slice 都要去掉（readMachine 与 readTap）
    # ⚠️ 2026-12-09 实测：这条**不可变异检测**
    #    readMachine / readTap 只**读** rows（for 循环 + rows[i]），从不改它
    #    ⇒ 去掉 slice() 后行为完全一致 ⇒ 无从观测
    #    ⇒ 保留 slice() 是**防御性代码**（防将来加排序/过滤时污染缓存），
    #      不是当前可验证的行为差异
    #    ⇒ 本变异标记为 SKIP，不参与判定
]

# 结构性断言：slice 必须存在（防将来被删掉而无人察觉）
STRUCTURAL = [
    ('slice() 在 readMachine', 'const rows = safe(() => {', '这处必须有 .slice()'),
    ('slice() 在 readTap', 'function readTap(ctx) {', '这处必须有 .slice()'),
]


def run_test():
    r = subprocess.run(['node', TEST], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', cwd=ROOT)
    out = (r.stdout or '') + (r.stderr or '')
    summary = ''
    for ln in out.split('\n'):
        if 'SUMMARY' in ln:
            summary = ln.strip()
    return r.returncode, summary, out


shutil.copy2(TARGET, BAK)
try:
    rc0, sum0, _ = run_test()
    print('基线: rc=%d  %s' % (rc0, sum0))
    if rc0 != 0:
        print('基线就红了，先修再测变异')
        sys.exit(1)

    print()
    print('=== 变异测试（每个都必须 FAIL）===')
    caught = 0
    total = 0
    for mut in MUTATIONS:
        name, old, new = mut[0], mut[1], mut[2]
        replace_all = len(mut) > 3 and mut[3]
        src = io.open(BAK, encoding='utf-8').read()
        if old not in src:
            print('  %-32s ⚠️ 找不到锚点，跳过' % name)
            continue
        total += 1
        patched = (src.replace(old, new) if replace_all
                   else src.replace(old, new, 1))
        io.open(TARGET, 'w', encoding='utf-8', newline='\n').write(patched)
        rc, summ, out = run_test()
        got = (rc != 0)
        if got:
            caught += 1
        # 提取第一个 FAIL 行
        fail_line = ''
        for ln in out.split('\n'):
            if 'FAIL' in ln:
                fail_line = ln.strip()[:60]
                break
        print('  %-32s rc=%d %s  %s' % (name, rc,
                                        '✅ 被抓' if got else '🔴 零区分力',
                                        fail_line))

    shutil.copy2(BAK, TARGET)
    rc1, sum1, _ = run_test()
    print()
    print('恢复后: rc=%d  %s' % (rc1, sum1))

    # 结构性断言：slice() 必须存在（不可变异检测，但可结构性检查）
    print()
    print('=== 结构性断言（不可变异检测的防御代码）===')
    src_now = io.open(TARGET, encoding='utf-8').read()
    struct_ok = 0
    for name, anchor, need in STRUCTURAL:
        i = src_now.find(anchor)
        if i < 0:
            print('  %-28s ⚠️ 锚点缺失' % name)
            continue
        seg = src_now[i:i + 900]
        has = '.slice()' in seg
        struct_ok += 1 if has else 0
        print('  %-28s %s  %s' % (name, '✅ 有' if has else '🔴 缺', need))

    ok_all = (caught == total) and rc1 == 0 and struct_ok == len(STRUCTURAL)
    print()
    print('总判定: %s（%d/%d 变异被抓 + %d/%d 结构性断言）'
          % ('PASS' if ok_all else 'FAIL', caught, total, struct_ok, len(STRUCTURAL)))
    sys.exit(0 if ok_all else 1)
finally:
    if os.path.isfile(BAK):
        shutil.copy2(BAK, TARGET)
        os.remove(BAK)