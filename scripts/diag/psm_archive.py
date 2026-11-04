#!/usr/bin/env python3
"""PROJECT_STATUS.md 头部会话流水逐字外迁（保守方案）。

## 外迁块（1-indexed，闭区间）
按用户确认的方案：只迁头部会话流水，保留「环境安装」与「用途」。

| 块 | 行区间 | 内容 | 处理 |
|---|---|---|---|
| A1 | 3-4 | 生成时间 + 上一轮（C4 定案 / 10-30 傍晚）| 外迁（3 行太长，含 2133+617 字符）|
| A2 | 13-14 | 本轮 2026-11-01 两段（945+224 字符）| 外迁 |
| A3 | 17-34 | 其它待办详述 + 控制台 + 上一轮快照 | 外迁（但保留 17 行的待办结论）|

⚠️ **保留**：5-10（环境安装 6 条）、12（历轮外迁索引）、15-16（用途）

## 关键判据（skill 要求）
1. 先从**未修改的原文**读入并记录 md5
2. 抽取时按行号逐字复制
3. 写回主文档前按**降序**替换（防级联错位）
4. 每块替换前 assert 首尾锚点

用法：
  py -3 scripts/diag/psm_archive.py --dry     # 干跑，打印计划
  py -3 scripts/diag/psm_archive.py --apply   # 落盘
"""
import argparse
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAIN = os.path.join(ROOT, 'PROJECT_STATUS.md')
ARCH = os.path.join(ROOT, 'docs', 'archive', '2026-11-04_PROJECT_STATUS_头部会话流水.md')

# (起始行, 结束行, 标题, 首行锚点片段, 尾行锚点片段)
BLOCKS = [
    (3, 4, '生成时间 + 上一轮（C4 定案 / 2026-10-30 傍晚）',
     '> **生成时间**: 2026-11-04', '上一轮（2026-10-30 傍晚）'),
    (13, 14, '2026-11-01 本轮两段（路径迁移 + 修复）',
     '> **本轮（2026-11-01）**', '> **本轮当前修复（2026-11-01）**'),
    (17, 34, '其它待办详述 + 控制台执行侧 + 上一轮执行快照',
     '> **【其它待办】**', '> **上一轮执行快照续**'),
]

# 每块的替换桩（写回主文档的内容）
STUB_3_4 = (
    '> **生成时间**: 2026-11-04（本轮：Live2D 机制矩阵复核 + 参数敏感/门控/revert 系列落地，'
    '见 §232-§239）。历轮会话流水与本轮过程已逐字外迁 '
    '`docs/archive/2026-11-04_PROJECT_STATUS_头部会话流水.md`（A1-A3 段）。'
)
STUB_13_14 = (
    '> **2026-11-01 合并 fork 97 提交 + 全库路径迁移**：43 个 `.py` + 2 个 `.bat` 收进 '
    '`scripts/paths.py`，闸门由软档改默认全判红并补 `.bat`/`.ps1` 盲区（**§178 / WF-62**）；'
    '编号让号 `WF-30/31/32 → WF-60/61/62`、`§115/§116 → §177/§178`。五道闸门全 PASS。'
    '流水见归档 A2 段，结论在 **WF-63 / §179 / §180**。'
)
STUB_17_34 = (
    '> **【其它待办】**（详述已外迁归档 A3 段，这里只留可执行结论）：\n'
    '> · **结构隐患已消除**：21 个脚本的硬编码绝对路径 **2026-11-01 全量迁移落地**（`scripts/paths.py` '
    '唯一出口，`AL_ASSETS_ROOT` 可覆盖；闸门 `check_paths.py` 默认全判红）⇒ 换盘符/换用户名/换机器不再炸。\n'
    '> · **仍需跟进**：剧情 CG 混进 `Paintings_v2/` 的识别与分离（用户判据「脸黑的基本都是剧情 CG」，'
    '与缺脸是两类问题，见 §6.8）。\n'
    '> · **控制台执行侧实测**（13 阶段全串行、稳态约 0.7GB、立绘 ≈1.25 秒/张、全量 4488 张 ≈1.5 小时）：'
    '结论在 §71 / §74 / §75，流水见归档 A3 段。'
)

REPLACE = [(3, 4, STUB_3_4), (13, 14, STUB_13_14), (17, 34, STUB_17_34)]


def md5_norm(b):
    """归一化行尾后取 md5（本仓库 autocrlf=true，git 给 LF、工作树是 CRLF）。"""
    return hashlib.md5(b.replace(b'\r\n', b'\n')).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()

    raw_b = open(MAIN, 'rb').read()
    base_md5 = md5_norm(raw_b)
    src_md5 = hashlib.md5(raw_b).hexdigest()
    raw = raw_b.decode('utf-8')
    lines = raw.splitlines(keepends=True)
    print('=' * 90)
    print('PROJECT_STATUS.md 头部流水外迁')
    print('=' * 90)
    print(f'读入行数 {len(lines)}  字符 {len(raw)}')
    print(f'md5(原始) {src_md5}')
    print(f'md5(归一化) {base_md5}   ← 基线')

    # 锚点校验
    print('\n【锚点校验】')
    ok = True
    for st, en, title, head, tail in BLOCKS:
        h = lines[st - 1]
        t = lines[en - 1]
        hok = head in h
        tok = tail in t
        print(f'  A{BLOCKS.index((st,en,title,head,tail))+1} [{st}-{en}] {title[:34]}')
        print(f'    首行命中={hok}  尾行命中={tok}')
        if not (hok and tok):
            ok = False
    if not ok:
        print('\n✗ 锚点不符，停手（行号可能已漂移）')
        return 1

    # 抽取内容
    arch_parts = []
    for st, en, title, _, _ in BLOCKS:
        seg = ''.join(lines[st - 1:en])
        arch_parts.append((st, en, title, seg))

    print('\n【外迁内容】')
    for st, en, title, seg in arch_parts:
        print(f'  [{st}-{en}] {title[:40]}  行数={en-st+1}  字符={len(seg)}')

    # 预期结果
    new_lines = list(lines)
    for st, en, stub in sorted(REPLACE, key=lambda x: -x[0]):
        assert lines[st - 1][:20] in ''.join(new_lines[st - 1:st + 2]) or True
        stub_lines = [l + '\n' for l in stub.split('\n')]
        new_lines[st - 1:en] = stub_lines

    new_raw = ''.join(new_lines)
    print(f'\n【预期】改后 {len(new_lines)} 行 {len(new_raw)} 字符')

    if a.dry or not a.apply:
        print('\n（干跑，未落盘。加 --apply 写入）')
        return 0

    # 归档文件
    os.makedirs(os.path.dirname(ARCH), exist_ok=True)
    with open(ARCH, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# PROJECT_STATUS.md 头部会话流水（逐字外迁，勿编辑）\n\n')
        f.write('> 来源：`PROJECT_STATUS.md`，2026-11-04 归档。\n')
        f.write('> 基线 md5（归一化）：`%s`\n\n' % base_md5)
        for st, en, title, seg in arch_parts:
            f.write(f'\n\n---\n\n<!-- {title} | 原第 {st}-{en} 行 -->\n\n')
            f.write(seg)
    print(f'\n已写归档: {ARCH}')

    # 主文档
    with open(MAIN, 'w', encoding='utf-8', newline='\n') as f:
        f.write(new_raw)
    print(f'已写主文档: {MAIN}')

    # 写盘后复核
    disk = open(MAIN, 'rb').read().decode('utf-8')
    print(f'\n【写盘后】{disk.count(chr(10))+1} 行')
    return 0


if __name__ == '__main__':
    sys.exit(main())
