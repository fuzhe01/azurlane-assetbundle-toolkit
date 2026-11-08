#!/usr/bin/env python3
"""S701 「判定区效果不对」的根因确认（回答用户前必须自己先验一遍）。

## 要确认的三条根因，以及"为什么长期没被发现"
① 两条独立判定链（costumeHitV 按坐标扫 / hitAll 按几何扫）
② actionFor(sk.key, name) 恒 null ⇒ 动作分支永不执行
③ cb 是 const，cb=null 抛 TypeError 被空 catch 吞掉

⇒ 每条都要给出「当前代码状态」+「为什么长期潜伏」
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SRC = os.path.join(ROOT, 'gallery_src', 'index.html')


def main():
    lines = io.open(SRC, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 94)
    print('S701 三条根因的当前状态')
    print('=' * 94)

    # ① 两条链
    print('\n【根因①】两条独立判定链')
    for nm, pat in (('costumeHitV', r'costumeHitV'), ('costumeHitAt', r'costumeHitAt'),
                    ('hitAll', r'const hitAll'), ('hitAt', r'const hitAt')):
        hits = [i + 1 for i, l in enumerate(lines)
                if re.search(pat, l) and not l.strip().startswith(('//', '*'))]
        print('  %-14s %d 处  %s' % (nm, len(hits), hits[:5]))

    # ② actionFor 调用点（看用的是 sk.key 还是 __l2ActionFor）
    print('\n【根因②】actionFor(sk.key,...) 调用点')
    for i, l in enumerate(lines):
        st = l.strip()
        if st.startswith(('//', '*', '/*')):
            continue
        if re.search(r'actionFor\(\s*sk\.key', l):
            print('  ⚠️ L%-6d 仍用 sk.key: %s' % (i + 1, st[:74]))
        elif re.search(r'__l2ActionFor\(', l) and 'window.__l2ActionFor' not in l:
            print('  ✅ L%-6d 用出口: %s' % (i + 1, st[:74]))

    # ③ const 与空 catch
    print('\n【根因③】静默失败面')
    empty_catch = [i + 1 for i, l in enumerate(lines)
                   if re.search(r'catch\s*\(\s*\w+\s*\)\s*\{\s*\}', l)]
    print('  空 catch（吞掉异常，无任何日志）: **%d 处**' % len(empty_catch))
    print('    前 12 处行号: %s' % empty_catch[:12])
    # 在 onUp 范围内的空 catch
    onup = None
    for i, l in enumerate(lines):
        if 'const onUp=e=>' in l:
            onup = i
            break
    if onup is not None:
        in_range = [x for x in empty_catch if onup + 1 <= x <= onup + 900]
        print('  其中在 onUp 作用域内: **%d 处**' % len(in_range))
        print('    行号: %s' % in_range[:10])

    # 判据层：为什么长期没被发现
    print('\n' + '=' * 94)
    print('为什么长期没被发现（三条）')
    print('=' * 94)
    print('''  ① **单模型验证**：改动后只测 1 个模型，而错位型（TouchIdle7→touch_idle8）
     只在部分皮肤出现 ⇒ 抽样抽不到（S672 做 6 模型才暴露）
  ② **兜底掩盖**：TouchHead/Body/Special 走 `_std` 兜底（不依赖 ACTION_MAP）
     ⇒ 根因② 对这三个区无影响 ⇒ 最常见的三点测不出问题
  ③ **静默失败**：空 catch 吞掉 TypeError/ReferenceError ⇒ 无报错、无日志
     ⇒ 症状表现为"点了没反应"，看起来像"判定区没做"，不像"代码抛错"
''')
    return 0


if __name__ == '__main__':
    sys.exit(main())