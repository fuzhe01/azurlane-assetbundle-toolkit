#!/usr/bin/env python3
"""S671 把「归档脚本重复运行覆盖已有归档」事故判据写进技能。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, '.agents', 'skills',
                 'project-doc-governance', 'SKILL.md')

ADD = '''
## §归档脚本必须幂等（2026-11-08 真实事故）

### 事故
```
S623 第一次跑 `archive_ps_25.py`：2.5 章 99 行 → `docs/archive/PROJECT_STATUS_2.5_Live2D还原_20261108.md`（99 行）✅
之后 STATUS 涨到 417 行，我又跑了一次同一个脚本
⇒ 它把主文档里**已经只剩 1 行索引**的「2.5 章」又"归档"了一次
⇒ **覆盖了原 99 行归档文件 ⇒ 只剩 2 行**
⇒ 靠 `git checkout HEAD -- <文件>` 才恢复
```

### 两条根因（都是我脚本的缺陷）
```
① 归档脚本**不检查目标文件是否已存在** ⇒ 重复运行即覆盖
② 章节锚点用 `### 2.5 `，而**索引行也是 `### 2.5 ...` 开头**
   ⇒ 匹配到索引行 ⇒ 把索引行当原文归档 ⇒ 覆盖
```

### ⇒ 判据（写归档脚本时必须五条全做）
```
① 目标文件已存在 ⇒ **拒绝运行**（除非显式 --force）
② 待归档块的非空行数 < 阈值（如 20）⇒ **拒绝运行**（索引行只有 1 行非空，明显异常）
③ 归档后核对：归档文件行数 ≥ 待归档块行数
④ 若目标已存在且要覆盖 ⇒ 先备份（.bak-<时间戳>）
⑤ 章节锚点必须能区分「真章节」与「已归档的索引行」
   —— 例：索引行带 `→ 详见`，锚点匹配时排除它
```

### 事后核对脚本（本项目的）
```
py -3 scripts/diag/check_archive_integrity.py
⇒ 列出每个归档文件的行数/非空行数/首行溯源注释
⇒ 非空行 < 20 即疑似「索引被当原文归档」
```

'''

def main():
    if not os.path.isfile(P):
        print('FAIL: 技能文件不存在 %s' % P)
        return 1
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    if '归档脚本必须幂等' in t:
        print('已存在')
        return 0
    m = re.search(r'version:\s*([\d.]+)', t)
    if m:
        old = m.group(1)
        parts = old.split('.')
        parts[-1] = str(int(parts[-1]) + 1)
        new = '.'.join(parts)
        t = t.replace('version: %s' % old, 'version: %s' % new, 1)
        print('version %s -> %s' % (old, new))
    else:
        print('WARN: version 未找到，仅追加内容')
    t = t.rstrip('\n') + '\n' + ADD
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('已追加「归档脚本必须幂等」')
    return 0


if __name__ == '__main__':
    sys.exit(main())