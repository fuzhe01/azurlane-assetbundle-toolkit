#!/usr/bin/env python3
"""盘点 gallery_src/index.html 里的「自造机制」，按真源依据分级。

## 分级标准（严格）
| 级别 | 含义 | 处置 |
|---|---|---|
| **HAS_TRUTH** | 有真源文件:行号 或 反汇编地址作依据 | 保留 |
| **PARTIAL** | 部分真源 + 部分推断 | 需逐条核，可保留但标注 |
| **INVENTED** | 纯自造（无真源） | **候选删除** |
| **PROVEN_REDUNDANT** | 已实测证明多余 | **直接删** |

已知 PROVEN_REDUNDANT：
· `pose_keep` —— A/B/C 对照实测 B ≡ C（Cubism motion 本就是叠加/保持语义，§见 PROJECT_STATUS）

用法:
  py -3 scripts/diag/cleanup_audit.py
"""
import re
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')

# (名字, 级别, 依据/说明)
ITEMS = [
    ('pose_keep', 'PROVEN_REDUNDANT',
     'A/B/C 对照实测 B≡C：Cubism motion 是叠加/保持语义，钉值纯冗余'),
    ('_writeDefaults', 'INVENTED',
     'Unity 语义类推（「变体切换要清残留」），无真源'),
    ('_wdv', 'INVENTED', '_writeDefaults 的配套变量'),
    ('restTick', 'INVENTED', '已证是补丁：为「无曲线参数拉回默认值」而生，反而破坏姿势'),
    ('paramExec', 'INVENTED', '我们自己设计的「谁最后写谁赢」优先级表'),
    ('_savedParameters', 'INVENTED', '我们自己设计的参数存档点'),
    ('saveParameters', 'INVENTED', '同上'),
    ('state_set_by_group', 'PARTIAL',
     '推断表；PROJECT_STATUS:1989 记「仅存作参考，不再用于 pin」'),
    ('costumePins', 'PARTIAL', '真源 Costume 表 + 手工接线'),
    ('COSTUME_LINK', 'PARTIAL', '手工配置，有真源交集判定辅助'),
    ('COSTUME_FOLLOW', 'PARTIAL', '已清空（T14 结论）'),
    ('STATE_TOGGLES', 'PARTIAL', '手工接线（§132 有 ship_l2d.json 权威表打底）'),
    ('dragGroupOf', 'INVENTED', '「编号轮转」猜法，PROJECT_STATUS 已记「按编号轮转是错的」'),
]


def main():
    src = open(HTML, encoding='utf-8').read()
    lines = src.split('\n')

    print('=' * 100)
    print('自造机制盘点（按真源依据分级）')
    print('=' * 100)
    print(f'\n{"名字":<24}{"级别":<20}{"出现":>6}  说明')
    print('-' * 100)
    for name, level, note in ITEMS:
        n = src.count(name)
        print(f'{name:<24}{level:<20}{n:>6}  {note[:60]}')

    # ---------- 定位 PROVEN_REDUNDANT / INVENTED 的行号 ----------
    print('\n' + '=' * 100)
    print('候选删除项的具体位置（行号 + 首行内容）')
    print('=' * 100)
    for name, level, note in ITEMS:
        if level not in ('PROVEN_REDUNDANT', 'INVENTED'):
            continue
        hits = [(i + 1, l.strip()[:100]) for i, l in enumerate(lines) if name in l]
        print(f'\n▌{name}  [{level}]  {len(hits)} 处')
        for ln, t in hits[:8]:
            print(f'  {ln:5d}| {t}')
        if len(hits) > 8:
            print(f'  … 还有 {len(hits)-8} 处')

    # ---------- 汇总 ----------
    print('\n' + '=' * 100)
    print('【汇总】')
    print('=' * 100)
    from collections import Counter
    c = Counter(lv for _, lv, _ in ITEMS)
    for k in ('PROVEN_REDUNDANT', 'INVENTED', 'PARTIAL', 'HAS_TRUTH'):
        print(f'  {k:<20}{c.get(k, 0)} 项')

    red = [n for n, lv, _ in ITEMS if lv == 'PROVEN_REDUNDANT']
    inv = [n for n, lv, _ in ITEMS if lv == 'INVENTED']
    print(f'\n  PROVEN_REDUNDANT（可直接删）: {red}')
    print(f'\n  INVENTED（需评估删后影响）: {inv}')
    print()
    print('  ⚠️ 删 INVENTED 前必须先量化影响面：')
    print('     这些机制在「没有真源」时被加进来，很可能是为了掩盖某个真实缺陷。')
    print('     直接删可能让那个缺陷重新暴露（这是「补丁抵补丁」的典型风险）。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
