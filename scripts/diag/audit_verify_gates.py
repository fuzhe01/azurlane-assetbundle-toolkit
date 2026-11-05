#!/usr/bin/env python3
"""B 步盘点：验收脚本里有多少是「打印器」而非闸门。

## 判据
```
闸门（可失败）: 结尾有 sys.exit(1) 的条件分支，或有 assert / 显式 raise
打印器      : 只有 print，最后无条件 return 0 / 直接结束
```
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

D = r'D:\azurlane-assetbundle-toolkit\scripts\diag'


def main():
    files = sorted(f for f in os.listdir(D) if f.startswith('verify') and f.endswith('.py'))
    gate, printer, unclear = [], [], []

    for f in files:
        p = os.path.join(D, f)
        src = open(p, encoding='utf-8', errors='ignore').read()
        # 排除 assertkit 自身
        if f == 'assertkit.py':
            continue
        # 闸门特征（`assertkit` 导入是**最可靠**的判据：它意味着用了 Assert 类）
        has_exit1 = ('assertkit' in src) or \
                    bool(re.search(r'sys\.exit\(\s*1\s*\)', src)) or \
                    bool(re.search(r'return\s+1\s*$', src, re.M)) or \
                    bool(re.search(r'\.finish\(\)', src)) or \
                    bool(re.search(r'Assert\(', src))
        has_assert = bool(re.search(r'\bassert\b', src))
        # 打印器特征：大量 print 判读建议
        n_print = len(re.findall(r'print\(', src))
        has_judge = bool(re.search(r'【判读】|判读：', src))

        if has_exit1 or has_assert:
            gate.append((f, 'sys.exit(1)' if has_exit1 else 'assert', n_print, has_judge))
        elif has_judge and n_print >= 5:
            printer.append((f, n_print, has_judge))
        else:
            unclear.append((f, n_print, has_judge))

    print('=' * 96)
    print('B 步盘点：verify_* 脚本是「闸门」还是「打印器」')
    print('=' * 96)
    print(f'\n  共 {len(files)} 个\n')
    print(f'【✅ 闸门（能失败）】{len(gate)} 个')
    for f, how, n, j in gate:
        print(f'  {f:<44} [{how}] print={n}')
    print(f'\n【❌ 打印器（不能失败）】{len(printer)} 个')
    for f, n, j in printer:
        print(f'  {f:<44} print={n}  有判读段={j}')
    if unclear:
        print(f'\n【? 未判定】{len(unclear)} 个')
        for f, n, j in unclear:
            print(f'  {f:<44} print={n}  有判读段={j}')
    print()
    print('=' * 96)
    print(f'  结论: 闸门 {len(gate)} / 打印器 {len(printer)} / 未判定 {len(unclear)}')
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())
