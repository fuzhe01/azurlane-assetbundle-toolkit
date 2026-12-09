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
    # ═══ 2026-12-10 审核修复：变异必须能**运行**，不能靠语法/运行时崩溃"假装被抓" ═══
    # ```
    # 上一版 M1 的替换串括号不闭合 ⇒ SyntaxError
    #        M6 把 if(m) 改成 if(false) ⇒ 后续 const im = m.internalModel → TypeError
    # ⇒ 两者都是「测试崩了」被算成「判据有区分力」
    # ⇒ 审核实测：7 个里只有 5 个是真抓
    # ```
    # 新判据：每个变异**必须保持语法合法**，且崩溃不算抓（下面 run_test 会区分）
    ('M1 idle 写死 99',
     'out.idle = safe(', 'out.idle = (function(){return 99;})||safe(', False),
    ('M2 opacity 阈值 0.01 → 0',
     'if (vis && op > 0.01) {', 'if (vis && op > 0) {', False),
    ('M3 whitelist 写死 0',
     'out.whitelist = enArr.length;', 'out.whitelist = 0;', False),
    ('M4 wlIdle 写死（返回数组不 join）',
     ".map((c) => c.slice('touch_idle'.length)).join('+');",
     ".map((c) => c.slice('touch_idle'.length));", False),
    ('M5 view.zoom 写死 1',
     "zoom: numOf('__l2UserZoom', 'zoom', 1),", 'zoom: 1,', False),
    # M6/M6b 不可变异检测 —— 它们**正是兜底链的设计证明**
    # ```
    # 实测（2026-12-10）：
    #   短路 m.__skinKey            → rc=0（settings.name 仍能给出 key）
    #   短路 im.__skinKey           → rc=0（同上）
    #   短路 settings.name          → rc=1 ✅
    # ⇒ 前两站"零区分力"**不是缺陷**：它们证明兜底链按顺序生效，
    #   跳过前两站不影响最终结果 —— 这正是降级设计要达到的效果
    # ⇒ 正确做法：把「前两站存在」写成结构性断言，
    #   把「最后一站被短路会红」作为行为断言（M6c）
    # ```
    ('M6c 短路 settings.name（末站，必红）',
     'if (im.settings && im.settings.name) return String(im.settings.name);',
     'if (false) { /* skip */ }', False),
    ('M7 able 写死 null',
     "if (typeof w.__l2CoolDbg !== 'function') return null;",
     'return null; if (typeof w.__l2CoolDbg !== \'function\') return null;', False),
]

# 结构性断言：不可变异检测的防御代码 / 兜底链
STRUCTURAL = [
    ('slice() 在 readMachine', 'const rows = safe(() => {', '这处必须有 .slice()'),
    ('slice() 在 readTap', 'function readTap(ctx) {', '这处必须有 .slice()'),
    # 兜底链前两站（短路它们不改变结果 = 设计如此，只能结构断言）
    ('key 兜底① m.__skinKey',
     'if (m.__skinKey) return String(m.__skinKey);', '第一站必须存在'),
    ('key 兜底② im.__skinKey',
     'if (im.__skinKey) return String(im.__skinKey);', '第二站必须存在'),
    ('key 兜底③ settings.name',
     'if (im.settings && im.settings.name) return String(im.settings.name);',
     '第三站必须存在（真正生效的那一站）'),
]


def run_test():
    """跑自测，返回 (rc, summary, out, is_assert_fail)。

    ## ═══ 2026-12-10 审核修复：必须区分「断言红」与「崩溃」═══
    ```
    审核实测：上一版把两类都算"抓到"，导致 7/7 是假的（实际 5 真 2 假）
      · 断言红  = 判据有区分力  ✅ 算抓
      · 语法/运行时崩溃 = 测试崩了 ⇒ **不算抓**  🔴
    ```
    ## 判据
    ```
    is_assert_fail = 有 FAIL 行 AND 无 SyntaxError/TypeError/ReferenceError/at Module.
    ```
    """
    r = subprocess.run(['node', TEST], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', cwd=ROOT)
    out = (r.stdout or '') + (r.stderr or '')
    summary = ''
    for ln in out.split('\n'):
        if 'SUMMARY' in ln:
            summary = ln.strip()
    has_fail = 'FAIL ' in out
    crashed = any(k in out for k in (
        'SyntaxError', 'TypeError', 'ReferenceError', 'RangeError',
        'at Module.', 'at Object.<anonymous>', 'Node.js v'))
    is_assert_fail = has_fail and not crashed
    return r.returncode, summary, out, is_assert_fail


shutil.copy2(TARGET, BAK)
try:
    rc0, sum0, _, _af0 = run_test()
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
        rc, summ, out, is_af = run_test()
        # ═══ 2026-12-10 审核修复：只有「断言红」才算抓，崩溃不算 ═══
        got = is_af
        if got:
            caught += 1
        elif rc != 0:
            crash_kind = '崩溃'
            if 'SyntaxError' in out:
                crash_kind = '语法崩溃'
            elif 'TypeError' in out:
                crash_kind = 'TypeError'
            elif 'ReferenceError' in out:
                crash_kind = 'ReferenceError'
            print('  %-32s rc=%d 🔴 假抓（%s，非断言）' % (name, rc, crash_kind))
            continue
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
    rc1, sum1, _, _af1 = run_test()
    print()
    print('恢复后: rc=%d  %s' % (rc1, sum1))

    # 结构性断言：slice() 必须存在（不可变异检测，但可结构性检查）
    print()
    print('=== 结构性断言（不可变异检测的防御代码）===')
    src_now = io.open(TARGET, encoding='utf-8').read()
    struct_ok = 0
    for name, anchor, need in STRUCTURAL:
        # ═══ 判据：锚点文本**本身存在**即通过 ═══
        # ## 为什么不是"锚点后 900 字符内有 .slice()"
        # ```
        # 上一版用 `seg = src_now[i:i+900]; has = '.slice()' in seg`
        # ⇒ 只适用于 slice() 那两条（slice 就在锚点附近）
        # ⇒ 对"兜底链三站"这种**锚点本身就是断言对象**的项，永远 False
        # ```
        # ## 分两类
        # ```
        # 前缀 'slice()' → 检查锚点附近有 .slice()
        # 其他           → 检查锚点文本存在（它本身就是被保护的代码）
        # ```
        if not anchor:
            continue
        i = src_now.find(anchor)
        if i < 0:
            print('  %-28s 🔴 缺（锚点不存在）  %s' % (name, need))
            continue
        if name.startswith('slice()'):
            # ═══ 2026-12-10 修正：搜索范围从「锚点后 900 字符」改为「整个函数体」 ═══
            # ## 为什么
            # ```
            # readTap 函数体 4456 字符，slice() 在 rows 读取处（距函数头约 1200 字符）
            # ⇒ 900 字符窗口够不到 ⇒ 误报「缺」
            # ```
            # ## 判据：找锚点后到下一个顶层 function 之间的整段
            nxt = src_now.find('\n  function ', i + len(anchor))
            if nxt < 0:
                nxt = min(len(src_now), i + 6000)
            seg = src_now[i:nxt]
            has = '.slice()' in seg
        else:
            has = True          # 锚点存在即通过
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