#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""l2d_dir_layout.py — Live2D 产物目录布局（SIREN 对齐）的唯一权威

## 背景（2026-12-13 用户定的顺序）
```
① 烘焙（数据自包含）   ✅ 264/264
② 目录对齐             ✅ 264/264
③ 改上游脚本           ← 本模块供上游调用
```

## 对齐后的布局（对标 SIREN）
```
Output/Live2D/<model>/
├─ <model>.moc3
├─ <model>.model3.json        ← Textures 指向 textures/、Motions 指向 motions/
├─ motions/<clip>.motion3.json  ← 主目录
├─ textures/texture_XX.png      ← 主目录
├─ motion/  → motions/ 的硬链接镜像   ← 兼容 196 处老脚本
└─ texture_XX.png → textures/ 的硬链接镜像
```

## 为什么保留旧路径镜像
`scripts/` 下有 196 处硬编码 `motion/`（主流程约 15 个 + 诊断/归档）。
直接改名会全断。硬链接镜像让「新结构对齐 SIREN」与「老脚本照常跑」同时成立，
且**不占额外磁盘**（同一 inode）。

## 用法（上游脚本调用）
```python
from l2d_dir_layout import (
    DIR_MOTIONS, DIR_TEXTURES,          # 'motions' / 'textures'
    model3_texture_ref,                  # 'textures/texture_00.png'
    model3_motion_ref,                   # 'motions/idle.motion3.json'
    ensure_motion_mirror(model_dir),     # 生成 motion/ 回链
    ensure_texture_mirror(model_dir),    # 生成根 png 回链
)
```
"""
import os

DIR_MOTIONS = 'motions'
DIR_TEXTURES = 'textures'
LEGACY_MOTION = 'motion'


def model3_texture_ref(filename):
    """model3.json 里 Textures 项：textures/<filename>"""
    base = os.path.basename(filename)
    return DIR_TEXTURES + '/' + base


def model3_motion_ref(filename):
    """model3.json 里 Motions[].File：motions/<filename>"""
    base = os.path.basename(filename)
    return DIR_MOTIONS + '/' + base


def _hardlink_dir(src, dst):
    """把 src 目录里的文件硬链接到 dst（只加不删，幂等）。返回新建数。"""
    if not os.path.isdir(src):
        return 0
    if not os.path.exists(dst):
        os.mkdir(dst)
    n = 0
    for f in os.listdir(src):
        sp, dp = os.path.join(src, f), os.path.join(dst, f)
        if os.path.isfile(sp) and not os.path.exists(dp):
            try:
                os.link(sp, dp)
                n += 1
            except OSError:
                # 跨卷或不支持硬链：退化为复制（极少发生）
                import shutil
                shutil.copy2(sp, dp)
                n += 1
    return n


def ensure_motion_mirror(model_dir):
    """新 motions/ → 旧 motion/ 回链（供老脚本读）。"""
    return _hardlink_dir(os.path.join(model_dir, DIR_MOTIONS),
                         os.path.join(model_dir, LEGACY_MOTION))


def ensure_texture_mirror(model_dir):
    """新 textures/ → 旧根 png 回链（供老脚本读）。"""
    return _hardlink_dir(os.path.join(model_dir, DIR_TEXTURES), model_dir)


def prepare_model_dir(model_dir):
    """新建模型目录后调用：建两个主目录，返回 (motions_path, textures_path)。"""
    mo = os.path.join(model_dir, DIR_MOTIONS)
    tx = os.path.join(model_dir, DIR_TEXTURES)
    os.makedirs(mo, exist_ok=True)
    os.makedirs(tx, exist_ok=True)
    return mo, tx


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    print('DIR_MOTIONS =', DIR_MOTIONS)
    print('DIR_TEXTURES =', DIR_TEXTURES)
    print('texture ref:', model3_texture_ref('texture_00.png'))
    print('motion ref :', model3_motion_ref('idle.motion3.json'))
