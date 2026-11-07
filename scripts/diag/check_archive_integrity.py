#!/usr/bin/env python3
"""S670 事故复盘 + 核对：归档脚本被重复运行覆盖已有归档文件。

## 事故（我造成的）
```
archive_ps_25.py（S623）第一次运行正确：2.5 章 99 行 → docs/archive/...（99 行）
S668 之后行数涨到 417，我又跑了一次 archive_ps_25.py
⇒ 它把**主文档里已经只剩 1 行索引**的「2.5 章」又"归档"了一次
⇒ 覆盖了原 99 行归档文件 ⇒ **只剩 2 行**
⇒ 已用 git checkout HEAD 恢复（99 行 + 首行注释正确）
```

## 根因（两条，都是我的脚本缺陷）
```
① 归档脚本**不检查目标文件是否已存在**
   ⇒ 数据来源应该是「主文档未归档的原文」，而不是"当前主文档里那条索引"
② 归档前的锚点检测用了 `### 2.5 `，而索引行也是 `### 2.5 ...` 开头
   ⇒ 匹配到索引行 ⇒ 把索引行当原文归档 ⇒ 覆盖
```

## 判据（写进技能）
```
归档脚本必须：
  ① 目标文件已存在 ⇒ **拒绝运行**（或加 --force）
  ② 归档前核对「待归档块的非空行数」> 阈值（索引行只有 1 行非空 ⇒ 明显异常）
  ③ 归档后核对「归档文件行数 ≥ 待归档块行数」
  ④ 归档文件写完前先备份旧文件（若已存在）
```

## 本脚本：核对恢复后的完整性
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    ps = io.open(os.path.join(ROOT, 'PROJECT_STATUS.md'), encoding='utf-8',
                 errors='ignore').read().replace('\r\n', '\n')
    print('=' * 90)
    print('S670 归档完整性核对')
    print('=' * 90)
    print('PROJECT_STATUS 行数: %d' % len(ps.split('\n')))

    arch_dir = os.path.join(ROOT, 'docs', 'archive')
    files = sorted(f for f in os.listdir(arch_dir) if '20261108' in f)
    print('')
    print('归档文件:')
    total = 0
    bad = []
    for f in files:
        p = os.path.join(arch_dir, f)
        txt = io.open(p, encoding='utf-8', errors='ignore').read()
        lines = txt.replace('\r\n', '\n').split('\n')
        nonempty = sum(1 for l in lines if l.strip())
        first = lines[0].strip() if lines else ''
        print('  %-56s %3d 行（非空 %3d）' % (f[:54], len(lines), nonempty))
        print('       %s' % first[:96])
        total += nonempty
        if nonempty < 20:
            bad.append((f, nonempty))
    print('')
    print('归档非空行合计: %d' % total)
    if bad:
        print('⚠️ 非空行 < 20 的文件（疑似索引被当原文归档）:')
        for f, n in bad:
            print('   %-50s %d 行' % (f[:48], n))
    else:
        print('✅ 所有归档文件非空行 ≥ 20，无"索引被当原文"迹象')
    return 0


if __name__ == '__main__':
    sys.exit(main())