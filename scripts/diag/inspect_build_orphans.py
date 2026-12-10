"""查 4 个 build_* 孤儿：写什么产物、能不能自动跑。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
TARGETS = ['build_cg_slots.py', 'build_map_state_sets.py',
           'build_state_set_from_interaction.py', 'build_talisman_state.py']

for n in TARGETS:
    p = os.path.join(ROOT, 'scripts', n)
    print('=' * 74)
    print(n)
    print('=' * 74)
    if not os.path.isfile(p):
        print('  ❌ 不存在')
        continue
    s = io.open(p, encoding='utf-8', errors='replace').read()
    lines = s.split('\n')
    print('  行数:', len(lines))

    # 写盘目标
    outs = set()
    for m in re.finditer(r"['\"]([\w./-]+\.json)['\"]", s):
        v = m.group(1)
        if 'OUT' in v or '.json' in v:
            outs.add(v)
    print('  提到的 .json:')
    for o in sorted(outs)[:8]:
        print('    ', o)

    # 参数模式
    has_argparse = 'argparse' in s
    has_write_flag = bool(re.search(r"--write|--apply|--all", s))
    has_main = 'def main(' in s
    print('  argparse:', has_argparse, ' 有 --write/--apply/--all:', has_write_flag, ' main():', has_main)

    # 无参时会不会干活
    m = re.search(r'if __name__', s)
    print('  有 __main__:', bool(m))

    # 关键：它写哪个文件
    for i, l in enumerate(lines, 1):
        if re.search(r"io\.open\([^)]*['\"]w['\"]", l) or 'json.dump' in l:
            print('    写盘 L%d: %s' % (i, l.strip()[:90]))
    print()
