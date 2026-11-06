#!/usr/bin/env python3
"""§386 修 7 个验证脚本的**固定 PREF**（连跑偶发失败的根因之一）。

## 背景（审核审计 15 步的现状）
```
固定 PREF:  **7/15**   ← 只有这 7 个有「profile 复用」风险
有轮询就绪:  **12/15**  ← 大部分已有轮询，问题主要不在就绪

固定 PREF 的 7 个：
  verify_visible_assert.py  (finalvis2)   ← 第 9 步
  verify_stopdrag_pos.py     (stopdrag3)  ← 第 10 步
  verify_truth_param.py      (truthfix)   ← 第 11 步
  verify_main_fallback.py    (mainfb)     ← 第 12 步
  verify_circle_drag.py      (circle)     ← 第 13 步
  verify_clear_save.py       (clrsave)    ← 第 14 步
  verify_heart_not_pinned.py (heartfix)   ← 第 15 步
```

## 缺陷（本轮累计 3 次）
```
第 4 步  连跑红 / 单跑全过
第 9 步  连跑红 / 单跑两次 8/8 全过
第 15 步 连跑红 / 单跑 7/7 全过
⇒ 每次都要人工「单跑复核」⇒ 这本身就是**闸门失效**
   （真回归来了也会被当成「连跑抖动」）
```

## 修法（每个 2 行）
```
PREF = os.path.join(ROOT, '.diag', 'finalvis2')
⇒ PREF = os.path.join(ROOT, '.diag', f'finalvis2_{int(time.time())}_{os.getpid()}')
⇒ 每次运行独立 profile，不复用 LevelDB 锁 / LocalStorage 残留
```

## 判据
```
改后：同一脚本**连跑 2 次**，两次都全过（不再需要单跑复核）
```
"""
import hashlib
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
DIAG = os.path.join(ROOT, 'scripts', 'diag')

TARGETS = [
    ('verify_visible_assert.py', 'finalvis2'),
    ('verify_stopdrag_pos.py', 'stopdrag3'),
    ('verify_truth_param.py', 'truthfix'),
    ('verify_main_fallback.py', 'mainfb'),
    ('verify_circle_drag.py', 'circle'),
    ('verify_clear_save.py', 'clrsave'),
    ('verify_heart_not_pinned.py', 'heartfix'),
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    dry = '--apply' not in sys.argv
    changed = skipped = failed = 0
    notes = []

    for fn, tag in TARGETS:
        fp = os.path.join(DIAG, fn)
        if not os.path.isfile(fp):
            notes.append(f'  ✗ {fn}: 不存在')
            failed += 1
            continue
        before = md5(fp)
        text = io.open(fp, encoding='utf-8', newline='').read()

        # 已经时间戳化 ⇒ 跳过
        if re.search(rf"{tag}_\{{int\(time\.time\(\)\)\}}", text) or \
           re.search(rf"{tag}_.*int\(time\.time", text):
            notes.append(f'  ⊘ {fn}: 已是时间戳 profile')
            skipped += 1
            continue

        # 找固定 PREF 的写法（三种常见形态）
        pats = [
            # 形态1：PREF = os.path.join(ROOT, '.diag', 'tag')
            (rf"PREF\s*=\s*os\.path\.join\(ROOT,\s*'\.diag',\s*'{tag}'\)",
             f"PREF = os.path.join(ROOT, '.diag', f'''{tag}_{{int(time.time())}}_{{os.getpid()}}''')"),
            # 形态2：PREF = os.path.join(ROOT, '.diag', "tag")
            (rf'PREF\s*=\s*os\.path\.join\(ROOT,\s*"\.diag",\s*"{tag}"\)',
             f"PREF = os.path.join(ROOT, '.diag', f'''{tag}_{{int(time.time())}}_{{os.getpid()}}''')"),
            # 形态3：PREF = '.diag/tag'
            (rf"PREF\s*=\s*['\"]\.?[\\\\/]?diag[\\\\/]{tag}['\"]",
             f"PREF = os.path.join(ROOT, '.diag', f'''{tag}_{{int(time.time())}}_{{os.getpid()}}''')"),
            # 形态4：DEBUG_DIR / PROF 之类
            (rf"(DEBUG_DIR|PROF|PROFILE|USER_DIR)\s*=\s*os\.path\.join\(ROOT,\s*'\.diag',\s*'{tag}'\)",
             f"\\1 = os.path.join(ROOT, '.diag', f'''{tag}_{{int(time.time())}}_{{os.getpid()}}''')"),
        ]
        hit = False
        for pat, repl in pats:
            m = re.search(pat, text)
            if m:
                if dry:
                    notes.append(f'  · {fn}: 将把 {tag} 固定 profile 改时间戳')
                else:
                    text = re.sub(pat, repl.replace('\\\\1', m.group(1) if m.groups() else ''), text, count=1)
                    notes.append(f'  ✅ {fn}: {tag} → 时间戳 profile')
                hit = True
                changed += 1
                break
        if not hit:
            notes.append(f'  ? {fn}: 未匹配到固定 {tag} 写法（需人工看）')
            skipped += 1
            continue

        if not dry:
            if md5(fp) != before:
                notes.append(f'  ✗ {fn}: 写前变了')
                failed += 1
                continue
            io.open(fp, 'w', encoding='utf-8', newline='').write(text)

    print('=' * 78)
    print(f'{"[dry-run]" if dry else "[apply]"} §386 修固定 PREF（连跑偶发失败根因）')
    print('=' * 78)
    for n in notes:
        print(n)
    print(f'\n  将改/已改 {changed}，跳过 {skipped}，失败 {failed}')
    if dry:
        print('\n加 --apply 实际写盘')
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())